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
    if (!notifIcon) return;
    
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
    if (!navLinks.length) return;
    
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
    if (!page) return;
    window.location.href = `${page}.html`;
  }

  async logout() {
    try {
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
    
    localStorage.clear();
    sessionStorage.clear();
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

// Global wrapper functions
function attachNavigation() { app.attachNavigation(); }
function attachHamburger() { app.attachHamburger(); }
function attachLogout() { app.attachLogout(); }

// Utilities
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

function clearForm(formElement) {
  formElement.reset();
  const previews = formElement.querySelectorAll('img.image-preview');
  previews.forEach(p => p.remove());
}

function setActiveNav(pageId) {
  document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
  const active = document.querySelector(`[data-page="${pageId}"]`);
  if (active) active.classList.add('active');
}

function displayRecommendation(data) {
  const resultDiv = document.querySelector("#result");
  if (!resultDiv || !data) return;

  const fertilizerValue = Array.isArray(data.fertilizer)
    ? data.fertilizer.join(", ")
    : (data.fertilizer ?? "");

  let html = `
    <h3>🌱 Recommendation Result</h3>
    <p><b>Crop:</b> ${data.crop || ""}</p>
    <p><b>Fertilizer:</b> ${fertilizerValue}</p>
  `;

  if (Array.isArray(data.seeds) && data.seeds.length > 0) {
    html += `<p><b>Seeds:</b> ${data.seeds.join(", ")}</p>`;
  }

  html += `
    <button id="askExpertBtn" class="btn btn-secondary" style="margin-top: 12px;">Ask Expert</button>
    <div id="expertStatus" style="margin-top:10px; color: var(--text-light);"></div>
  `;

  resultDiv.innerHTML = html;

  const askExpertBtn = document.querySelector("#askExpertBtn");
  if (askExpertBtn) {
    askExpertBtn.addEventListener("click", askExpert);
  }
}

function getRecommendation(event) {
  if (event) event.preventDefault();

  console.log("Get Recommendation clicked");

  const selectedCrop = document.querySelector("#crop")?.value || "";
  const selectedLocation = document.querySelector("#location")?.value || "";
  const selectedMode = document.querySelector("#mode")?.value || "new";
  const resultDiv = document.querySelector("#result");

  if (resultDiv) {
    resultDiv.innerHTML = "⏳ Processing...";
  }

  const payload = {
    crop: selectedCrop || "",
    location: selectedLocation || "",
    mode: selectedMode || "new"
  };

  fetch("http://127.0.0.1:5000/recommendation/full", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    credentials: "include",
    body: JSON.stringify(payload)
  })
    .then(res => res.json())
    .then(data => {
      console.log("Recommendation Response:", data);
      window.latestRecommendation = data;
      if (data) {
        displayRecommendation(data);
      }
    })
    .catch(err => {
      console.error("Recommendation Error:", err);
      if (resultDiv) {
        resultDiv.innerHTML = "❌ Server error. Please try again.";
      }
    });
}

function askExpert() {
  console.log("Ask Expert clicked");

  if (!window.latestRecommendation) {
    console.error("No recommendation data available");
    return;
  }

  const rec = window.latestRecommendation;
  const fertilizerValue = Array.isArray(rec.fertilizer)
    ? rec.fertilizer.join(", ")
    : (rec.fertilizer ?? "");

  const payload = {
    crop: rec.crop || "",
    location: rec.location || "",
    mode: rec.mode || "",
    fertilizer: fertilizerValue,
    query_text: `Crop: ${rec.crop || ""} | Location: ${rec.location || ""} | Mode: ${rec.mode || ""} | Fertilizer: ${fertilizerValue}`
  };

  fetch("http://127.0.0.1:5000/expert/query", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    credentials: "include",
    body: JSON.stringify(payload)
  })
    .then(res => res.json())
    .then(data => {
      console.log("Expert Response:", data);
      const expertStatus = document.querySelector("#expertStatus");
      if (expertStatus) {
        expertStatus.innerHTML = data?.success
          ? "✅ Query sent to expert successfully."
          : `❌ ${data?.message || "Failed to send query."}`;
      }
    })
    .catch(err => {
      console.error("Expert Error:", err);
      const expertStatus = document.querySelector("#expertStatus");
      if (expertStatus) {
        expertStatus.innerHTML = "❌ Failed to send query.";
      }
    });
}

document.addEventListener("DOMContentLoaded", function () {
  const recommendationForm = document.querySelector("#recommendationForm");
  const getRecommendationBtn = document.querySelector("#getRecommendationBtn");
  const askExpertBtn = document.querySelector("#askExpertBtn");

  if (recommendationForm) {
    recommendationForm.addEventListener("submit", getRecommendation);
  } else if (getRecommendationBtn) {
    getRecommendationBtn.addEventListener("click", getRecommendation);
  }

  if (askExpertBtn) {
    askExpertBtn.addEventListener("click", askExpert);
  }
});