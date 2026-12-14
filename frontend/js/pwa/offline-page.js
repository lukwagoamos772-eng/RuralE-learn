const badge = document.getElementById('conn');
const paint = () => { badge.textContent = navigator.onLine ? 'Back online' : 'Offline'; badge.className = `badge ${navigator.onLine ? 'success' : 'warning'}`; };
window.addEventListener('online', paint); window.addEventListener('offline', paint); paint();
document.getElementById('retry').addEventListener('click', () => { if (navigator.onLine) location.href = '/'; else paint(); });
