byId('loginForm').onsubmit = async event => {
  event.preventDefault();
  const button = event.currentTarget.querySelector('button');
  if (button.disabled) return;
  button.disabled = true;
  byId('loginStatus').textContent = 'Signing in…';
  try {
    await requestApi('login', {username: byId('username').value.trim(), password: byId('password').value});
    location.href = '/admin';
  } catch (error) {
    byId('loginStatus').textContent = error.message;
    button.disabled = false;
  }
};
