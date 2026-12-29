// Talks to the local server.
const CLOSED = 'Stem Garden is closed. Open it again to continue';

const url = (route, query = {}) => {
  const text = new URLSearchParams(query).toString();
  return `/api/${route.map(encodeURIComponent).join('/')}${text && '?' + text}`;
};

async function request(route, query, options) {
  const response = await fetch(url(route, query), options).catch(() => { throw new Error(CLOSED); });
  if (response.ok) return response;
  const { error } = await response.json().catch(() => ({ error: `the server answered ${response.status}` }));
  throw new Error(error);
}

export const read = async (route) => (await request(route)).json();

export const send = async (method, route, query) =>
  (await request(route, query, { method, headers: { 'X-Stem-Garden': '1' } })).json();

export const sound = async (route, query) => (await request(route, query)).arrayBuffer();

// fetch does not tell how much has been uploaded; XMLHttpRequest does.
export const upload = (file, options, onProgress) => new Promise((resolve, reject) => {
  const post = new XMLHttpRequest();
  post.open('POST', url(['songs'], { name: file.name, ...options }));
  post.setRequestHeader('X-Stem-Garden', '1');
  post.responseType = 'json';
  post.upload.onprogress = (e) => onProgress(e.loaded / e.total);
  post.onload = () => post.status === 200 ? resolve(post.response) : reject(new Error(post.response?.error ?? 'the upload failed'));
  post.onerror = () => reject(new Error(CLOSED));
  post.send(file);
});
