// Create elements and format values.
export function h(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'data') Object.assign(node.dataset, value);
    else if (value === true) node.setAttribute(key, '');
    else if (value !== false && value != null) node.setAttribute(key, value);
  }
  node.append(...children.flat().filter(Boolean));
  return node;
}

export const button = (text, onclick, className = '') => h('button', { type: 'button', class: className, onclick }, text);

export const bar = (progress, name) => h('progress', { max: 1, value: progress, 'aria-label': name });

export const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

export const percent = (f) => `${Math.floor(f * 100)}%`;
