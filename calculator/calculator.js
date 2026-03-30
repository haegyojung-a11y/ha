'use strict';

const state = {
  current: '0',
  previous: null,
  operator: null,
  waitingForOperand: false,
  expression: '',
};

const resultEl = document.getElementById('result');
const expressionEl = document.getElementById('expression');

function updateDisplay() {
  resultEl.textContent = formatNumber(state.current);
  expressionEl.textContent = state.expression;
}

function formatNumber(value) {
  const num = parseFloat(value);
  if (isNaN(num)) return value;
  if (Math.abs(num) >= 1e15) return num.toExponential(6);
  return value.replace(/\B(?=(\d{3})+(?!\d))/g, ',').replace(/,(\d+)$/, (_, d) => ',' + d);
}

function inputDigit(digit) {
  if (state.waitingForOperand) {
    state.current = digit;
    state.waitingForOperand = false;
  } else {
    state.current = state.current === '0' ? digit : state.current + digit;
  }
}

function inputDecimal() {
  if (state.waitingForOperand) {
    state.current = '0.';
    state.waitingForOperand = false;
    return;
  }
  if (!state.current.includes('.')) {
    state.current += '.';
  }
}

function handleOperator(op) {
  const current = parseFloat(state.current);

  if (state.operator && !state.waitingForOperand) {
    const result = calculate(parseFloat(state.previous), current, state.operator);
    state.current = String(result);
    state.expression = `${formatNumber(String(result))} ${op}`;
  } else {
    state.expression = `${formatNumber(state.current)} ${op}`;
  }

  state.previous = state.current;
  state.operator = op;
  state.waitingForOperand = true;

  document.querySelectorAll('.btn-operator').forEach(b => b.classList.remove('active'));
  document.querySelector(`[data-value="${op}"]`)?.classList.add('active');
}

function calculate(a, b, op) {
  switch (op) {
    case '+': return a + b;
    case '−': return a - b;
    case '×': return a * b;
    case '÷': return b !== 0 ? a / b : 'Error';
    default: return b;
  }
}

function handleEquals() {
  if (!state.operator || state.waitingForOperand) return;

  const a = parseFloat(state.previous);
  const b = parseFloat(state.current);
  const result = calculate(a, b, state.operator);

  state.expression = `${formatNumber(state.previous)} ${state.operator} ${formatNumber(state.current)} =`;
  state.current = String(result);
  state.previous = null;
  state.operator = null;
  state.waitingForOperand = true;

  document.querySelectorAll('.btn-operator').forEach(b => b.classList.remove('active'));
}

function handleClear() {
  state.current = '0';
  state.previous = null;
  state.operator = null;
  state.waitingForOperand = false;
  state.expression = '';
  document.querySelectorAll('.btn-operator').forEach(b => b.classList.remove('active'));
}

function handleToggleSign() {
  const num = parseFloat(state.current);
  if (!isNaN(num) && num !== 0) {
    state.current = String(-num);
  }
}

function handlePercent() {
  const num = parseFloat(state.current);
  if (!isNaN(num)) {
    state.current = String(num / 100);
  }
}

document.querySelector('.buttons').addEventListener('click', (e) => {
  const btn = e.target.closest('.btn');
  if (!btn) return;

  const { action, value } = btn.dataset;

  switch (action) {
    case 'digit':     inputDigit(value); break;
    case 'decimal':   inputDecimal(); break;
    case 'operator':  handleOperator(value); break;
    case 'equals':    handleEquals(); break;
    case 'clear':     handleClear(); break;
    case 'toggle-sign': handleToggleSign(); break;
    case 'percent':   handlePercent(); break;
  }

  updateDisplay();
});

document.addEventListener('keydown', (e) => {
  const keyMap = {
    '0': () => inputDigit('0'), '1': () => inputDigit('1'),
    '2': () => inputDigit('2'), '3': () => inputDigit('3'),
    '4': () => inputDigit('4'), '5': () => inputDigit('5'),
    '6': () => inputDigit('6'), '7': () => inputDigit('7'),
    '8': () => inputDigit('8'), '9': () => inputDigit('9'),
    '.': inputDecimal,
    '+': () => handleOperator('+'),
    '-': () => handleOperator('−'),
    '*': () => handleOperator('×'),
    '/': () => { e.preventDefault(); handleOperator('÷'); },
    'Enter': handleEquals, '=': handleEquals,
    'Escape': handleClear, 'Backspace': () => {
      if (!state.waitingForOperand && state.current.length > 1) {
        state.current = state.current.slice(0, -1);
      } else {
        state.current = '0';
      }
    },
  };
  keyMap[e.key]?.();
  updateDisplay();
});

updateDisplay();
