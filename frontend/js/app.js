// KrishiSetu - Main Application
// ==============================

class KrishiSetu {
  constructor() {
    this.currentPage = null;
    this.userRole = localStorage.getItem('userRole') || 'farmer';
    this.authToken = localStorage.getItem('authToken');
    this.apiBase = 'http://127.0.0.1:5000';
    this.init();
  }

  init() {
    this.setupEventListeners();
  }

  setupEventListeners() {
    document.addEventListener('DOMContentLoaded', () => {
      this.attachNavigation();
      this.attachHamburger();
      this.attachLogout();
      this.attachNotification();
      this.attachProfileIcon();
    });
  }

  attachHamburger() {
    const hamburger = document.querySelector('.hamburger');
    const sidebar = document.querySelector('.sidebar');
    if (hamburger && sidebar) {
      hamburger.addEventListener('click', () => {
        sidebar.classList.toggle('collapsed');
      });
    }
  }

  attachNotification() {
    const notifIcon = document.querySelector('.notification-icon');
    if (!notifIcon) return; // Guard: element must exist
    
    notifIcon.addEventListener('click', () => {
      try {
        const notifications = JSON.parse(localStorage.getItem('notifications') || '[]');
        const hasNotifications = notifications.length > 0;
        
        let message = hasNotifications 
          ? `You have ${notifications.length} notification(s):\n\n` + 
            notifications.map((n, i) => `${i+1}. ${n}`).join('\n')
          : 'No new notifications';
        
        alert(message);
      } catch (e) {
        alert('No new notifications');
      }
    });
  }

  attachProfileIcon() {
    const profileIcon = document.querySelector('.profile-icon');
    if (!profileIcon) return;
    
    profileIcon.addEventListener('click', () => {
      const username = localStorage.getItem('userName') || 'User';
      const confirm = window.confirm(`Logout ${username}?`);
      if (confirm) {
        this.logout();
      }
    });
  }

  attachNavigation() {
    const navLinks = document.querySelectorAll('.nav-link');
    if (!navLinks.length) return; // Guard: nav links must exist
    
    navLinks.forEach(link => {
      link.addEventListener('click', (e) => {
        const page = link.dataset?.page;
        if (page) {
          e.preventDefault();
          this.navigate(page);
          navLinks.forEach(l => l.classList.remove('active'));
          link.classList.add('active');
        }
      });
    });
  }

  attachLogout() {
    const logoutBtn = document.querySelector('.logout-btn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', () => {
        this.logout();
      });
    }
  }

  navigate(page) {
    if (!page) return; // Guard: page must be defined
    window.location.href = `${page}.html`;
  }

  async logout() {
    try {
      // Call backend to destroy session
      const response = await fetch(`${this.apiBase}/auth/logout`, {
        method: 'POST',
        credentials: 'include'
      });
      
      if (!response.ok) {
        console.warn('Logout API returned:', response.status);
      }
    } catch (e) {
      console.warn('Logout API error:', e.message);
    }
    
    // Clear all stored data
    localStorage.clear();
    sessionStorage.clear();
    
    // Redirect to login (already in pages directory)
    window.location.href = 'login.html';
  }

  showLoading(element) {
    element.innerHTML = '<div class="loading-container"><div class="loading-spinner"></div><p class="loading-text">Processing...</p></div>';
  }

  showAlert(container, message, type = 'success') {
    const iconMap = { success: '✓', danger: '✕', info: 'ℹ' };
    const html = `<div class="alert alert-${type}"><span class="alert-icon">${iconMap[type]}</span>${message}</div>`;
    container.insertAdjacentHTML('beforeend', html);
    setTimeout(() => container.lastChild?.remove(), 4000);
  }

  async apiCall(endpoint, method = 'GET', data = null, formData = null) {
    const options = {
      method,
      credentials: 'include',   
      headers: this.authToken ? { 'Authorization': `Bearer ${this.authToken}` } : {}
    };

    if (formData) {
      options.body = formData;
    } else {
      options.headers = options.headers || {};
      options.headers['Content-Type'] = 'application/json';
      if (data) options.body = JSON.stringify(data);
    }
    
    try {
      const response = await fetch(`${this.apiBase}${endpoint}`, options);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return await response.json();
    } catch (error) {
      console.error('API Error:', error);
      throw error;
    }
  }

  formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-IN', { year: 'numeric', month: 'short', day: 'numeric' });
  }

  showNotification(message, type = 'info') {
    const badge = document.querySelector('.notification-badge');
    if (badge) {
      badge.textContent = parseInt(badge.textContent || 0) + 1;
    }
  }
}

// Initialize on load
const app = new KrishiSetu();

// Global wrapper functions for page compatibility
function attachNavigation() {
  app.attachNavigation();
}

function attachHamburger() {
  app.attachHamburger();
}

function attachLogout() {
  app.attachLogout();
}

// Utility: Disable button while loading
function setButtonLoading(btn, isLoading) {
  if (isLoading) {
    btn.disabled = true;
    btn.classList.add('btn-loading');
    btn.dataset.originalText = btn.textContent;
  } else {
    btn.disabled = false;
    btn.classList.remove('btn-loading');
    btn.textContent = btn.dataset.originalText || btn.textContent;
  }
}

// Utility: Form validation
function validateForm(formElement) {
  const requiredFields = formElement.querySelectorAll('[required]');
  for (let field of requiredFields) {
    if (!field.value.trim()) {
      app.showAlert(formElement, `Please fill in all required fields`, 'danger');
      return false;
    }
  }
  return true;
}

// Utility: Clear form
function clearForm(formElement) {
  formElement.reset();
  const previews = formElement.querySelectorAll('img.image-preview');
  previews.forEach(p => p.remove());
}

// Utility: Match active nav item
function setActiveNav(pageId) {
  document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
  const active = document.querySelector(`[data-page="${pageId}"]`);
  if (active) active.classList.add('active');
}
