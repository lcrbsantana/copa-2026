/* =====================================================
   Copa 2026 — Betting System JS
   ===================================================== */

// Estado atual do modal
let currentGameId = null;
let currentSelections = {};  // key: "groupId_rowIndex" → option
let currentSubmitted = false;

// =====================================================
// SIDEBAR TOGGLE (mobile)
// =====================================================
document.addEventListener('DOMContentLoaded', () => {
  const toggle  = document.getElementById('sidebarToggle');
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebarOverlay');

  if (toggle) {
    toggle.addEventListener('click', () => {
      sidebar.classList.toggle('open');
      overlay.classList.toggle('show');
    });
  }
  if (overlay) {
    overlay.addEventListener('click', () => {
      sidebar.classList.remove('open');
      overlay.classList.remove('show');
    });
  }

  // Fecha o modal e salva estado ao fechar
  const betModal = document.getElementById('betModal');
  if (betModal) {
    betModal.addEventListener('hide.bs.modal', onModalClose);
  }
});

// =====================================================
// Gera <img> de bandeira a partir do código ISO
// =====================================================
function flagImg(code, h = 16) {
  if (!code || code.startsWith('A Definir')) return '';
  return `<img src="https://flagcdn.com/20x15/${code}.png" alt="${code}"
    style="height:${h}px;border-radius:2px;box-shadow:0 1px 3px rgba(0,0,0,.25);vertical-align:middle;margin-right:4px;" loading="lazy">`;
}

// =====================================================
// ABRIR MODAL DE APOSTAS
// =====================================================
function openBetModal(gameId, homeTeam, homeFlag, awayTeam, awayFlag, group, gameDate, gameTime) {
  currentGameId = gameId;

  const homeHtml = flagImg(homeFlag) + `<strong>${homeTeam}</strong>`;
  const awayHtml = flagImg(awayFlag) + `<strong>${awayTeam}</strong>`;

  // Cabeçalho do modal
  document.getElementById('betModalLabel').textContent = 'Apostas do Jogo';
  document.getElementById('modalGameInfo').innerHTML =
    `<span style="font-size:.85rem;opacity:.85;">${group} &bull; ${homeHtml} <span style="opacity:.7">vs</span> ${awayHtml} &bull; ${formatDate(gameDate)} ${gameTime}</span>`;

  // Loading
  document.getElementById('betModalBody').innerHTML =
    '<div class="text-center py-5"><div class="spinner-border text-primary"></div><p class="mt-2 text-muted">Carregando apostas…</p></div>';
  document.getElementById('modalStatusInfo').textContent = '';

  new bootstrap.Modal(document.getElementById('betModal')).show();

  // Busca apostas salvas
  fetch(`/api/bets/${gameId}`)
    .then(r => r.json())
    .then(data => {
      if (data.error) {
        document.getElementById('betModalBody').innerHTML =
          `<div class="alert alert-warning m-3"><i class="fa-solid fa-triangle-exclamation me-2"></i>${data.error}</div>`;
        return;
      }
      currentSelections = data.selections || {};
      currentSubmitted  = data.is_submitted || false;
      renderBetModal(homeTeam, awayTeam);
    })
    .catch(() => {
      document.getElementById('betModalBody').innerHTML =
        '<div class="alert alert-danger m-3">Erro ao carregar apostas.</div>';
    });
}

// =====================================================
// RENDERIZAR CONTEÚDO DO MODAL
// =====================================================
function renderBetModal(homeTeam, awayTeam) {
  const BETTING_OPTIONS = window.BETTING_OPTIONS || [];
  let html = '<div class="p-2">';

  BETTING_OPTIONS.forEach(grp => {
    html += `
      <div class="bet-group-section">
        <div class="bet-group-header">
          <i class="fa-solid fa-tag"></i> ${grp.name}
        </div>
        <div class="bet-group-body">`;

    grp.rows.forEach((rowOpts, rowIdx) => {
      const key = `${grp.id}_${rowIdx}`;
      const selectedOpt = currentSelections[key] || null;
      html += '<div class="bet-row">';
      rowOpts.forEach(opt => {
        let cls = 'bet-option-btn';
        if (selectedOpt === opt) {
          cls += currentSubmitted ? ' selected-submitted' : ' selected';
        }
        // Substitui "Casa"/"Fora" pelos nomes reais
        let label = opt
          .replace(/\bCasa\b/g, homeTeam.replace(/^.*? /, '').trim() || 'Casa')
          .replace(/\bFora\b/g, awayTeam.replace(/^.*? /, '').trim() || 'Fora');
        html += `<button class="${cls}" onclick="selectOption('${grp.id}', ${rowIdx}, '${escHtml(opt)}')">${escHtml(opt)}</button>`;
      });
      html += '</div>';
    });

    html += '</div></div>';
  });

  html += '</div>';

  document.getElementById('betModalBody').innerHTML = html;
  updateModalStatus();
}

// =====================================================
// SELECIONAR OPÇÃO
// =====================================================
function selectOption(groupId, rowIndex, option) {
  const key = `${groupId}_${rowIndex}`;
  const wasSelected = currentSelections[key] === option;

  if (wasSelected) {
    // Deseleciona (toggle)
    delete currentSelections[key];
    // Remove do servidor
    saveSelection(groupId, rowIndex, null, true);
  } else {
    currentSelections[key] = option;
    currentSubmitted = false;  // volta para "em preenchimento"
    saveSelection(groupId, rowIndex, option, false);
  }

  refreshButtons(groupId, rowIndex);
  updateModalStatus();
}

// =====================================================
// ATUALIZAR BOTÕES VISUALMENTE
// =====================================================
function refreshButtons(groupId, rowIndex) {
  const key = `${groupId}_${rowIndex}`;
  const sel = currentSelections[key] || null;

  // Busca todos os botões desta linha
  document.querySelectorAll('#betModalBody .bet-option-btn').forEach(btn => {
    const onclick = btn.getAttribute('onclick') || '';
    if (onclick.includes(`'${groupId}', ${rowIndex},`)) {
      btn.classList.remove('selected', 'selected-submitted');
      const optMatch = onclick.match(/'([^']+)'\)$/);
      if (optMatch && optMatch[1] === sel) {
        btn.classList.add(currentSubmitted ? 'selected-submitted' : 'selected');
      }
    }
  });
}

// =====================================================
// SALVAR SELEÇÃO VIA API
// =====================================================
function saveSelection(groupId, rowIndex, option, isDelete) {
  if (isDelete) {
    // Podemos simplesmente não enviar ou enviar uma limpeza
    // (o backend mantém o UNIQUE constraint, então apenas não enviamos)
    return;
  }
  fetch('/api/bets/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      game_id:   currentGameId,
      group_id:  groupId,
      row_index: rowIndex,
      option:    option
    })
  }).catch(() => {}); // silencioso
}

// =====================================================
// ENVIAR APOSTAS
// =====================================================
function submitBets() {
  if (!currentGameId) return;
  if (Object.keys(currentSelections).length === 0) {
    alert('Selecione pelo menos uma opção antes de enviar.');
    return;
  }

  const btn = document.getElementById('btnSubmitBets');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Enviando…';

  fetch('/api/bets/submit', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ game_id: currentGameId })
  })
    .then(r => r.json())
    .then(data => {
      if (data.ok) {
        currentSubmitted = true;
        // Atualiza botões para verde
        document.querySelectorAll('#betModalBody .bet-option-btn.selected').forEach(b => {
          b.classList.replace('selected', 'selected-submitted');
        });
        updateModalStatus();
        btn.innerHTML = '<i class="fa-solid fa-check me-2"></i>Enviado!';
        btn.classList.add('submitted');
        btn.disabled = false;
        // Atualiza farol na página
        updateGameFarol(currentGameId, 'enviado');
      }
    })
    .catch(() => {
      btn.innerHTML = '<i class="fa-solid fa-paper-plane me-2"></i>Enviar Apostas';
      btn.disabled = false;
    });
}

// =====================================================
// ATUALIZAR STATUS NO MODAL
// =====================================================
function updateModalStatus() {
  const info = document.getElementById('modalStatusInfo');
  const btn  = document.getElementById('btnSubmitBets');
  if (!info || !btn) return;

  const count = Object.keys(currentSelections).length;

  if (currentSubmitted) {
    info.innerHTML = '<span class="text-success fw-semibold"><i class="fa-solid fa-check-circle me-1"></i>Apostas enviadas</span>';
    btn.innerHTML  = '<i class="fa-solid fa-rotate me-2"></i>Alterar Apostas';
    btn.classList.add('submitted');
    btn.disabled = false;
  } else if (count > 0) {
    info.innerHTML = `<span class="text-warning fw-semibold"><i class="fa-solid fa-pen me-1"></i>${count} seleção(ões) pendente(s)</span>`;
    btn.innerHTML  = '<i class="fa-solid fa-paper-plane me-2"></i>Enviar Apostas';
    btn.classList.remove('submitted');
    btn.disabled = false;
  } else {
    info.innerHTML = '<span class="text-muted">Nenhuma seleção feita</span>';
    btn.innerHTML  = '<i class="fa-solid fa-paper-plane me-2"></i>Enviar Apostas';
    btn.classList.remove('submitted');
    btn.disabled = false;
  }
}

// =====================================================
// FECHAR MODAL — salva seleções no servidor se pendentes
// =====================================================
function onModalClose() {
  if (!currentGameId || currentSubmitted) return;
  // As seleções já foram salvas individualmente via saveSelection()
  // Atualiza o farol visualmente
  const count = Object.keys(currentSelections).length;
  if (count > 0) {
    updateGameFarol(currentGameId, 'preenchendo');
  } else {
    updateGameFarol(currentGameId, 'pendente');
  }
}

// =====================================================
// ATUALIZAR FAROL NA LISTA DE JOGOS
// =====================================================
function updateGameFarol(gameId, status) {
  // Atualiza todos os game-row / game-card que correspondem a este jogo
  const labels = { enviado: 'Enviado', preenchendo: 'Preenchendo', pendente: 'Pendente' };
  document.querySelectorAll(`[onclick^="openBetModal(${gameId},"]`).forEach(card => {
    const farol = card.querySelector('.farol');
    if (!farol) return;
    farol.className = `farol farol-${status}`;
    const lbl = farol.querySelector('.farol-label');
    if (lbl) lbl.textContent = labels[status] || status;
  });
}

// =====================================================
// HELPERS
// =====================================================
function formatDate(dateStr) {
  if (!dateStr) return '';
  const [y, m, d] = dateStr.split('-');
  return `${d}/${m}/${y}`;
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
