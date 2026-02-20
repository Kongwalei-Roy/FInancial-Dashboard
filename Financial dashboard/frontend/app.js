// Configuration
const API_URL = 'http://localhost:5000/api';
const USER_ID = 1; // In production, this would come from authentication

// Socket.IO connection
const socket = io('http://localhost:5000');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadAlerts();
    loadWatchlist();
    setupSocketListeners();
    setupEventListeners();
});

// Socket.IO listeners
function setupSocketListeners() {
    socket.on('connect', () => {
        console.log('Connected to server');
        showToast('Connected to real-time updates', 'success');
    });

    socket.on('price_update', (data) => {
        updatePriceDisplay(data);
    });

    socket.on('disconnect', () => {
        console.log('Disconnected from server');
        showToast('Disconnected from real-time updates', 'warning');
    });
}

// Event listeners
function setupEventListeners() {
    document.getElementById('alert-form').addEventListener('submit', (e) => {
        e.preventDefault();
        createAlert();
    });

    // Auto-refresh prices every 30 seconds
    setInterval(() => {
        const watchlistItems = document.querySelectorAll('.watchlist-item');
        const symbols = Array.from(watchlistItems).map(item => item.dataset.symbol);
        if (symbols.length > 0) {
            refreshPrices(symbols);
        }
    }, 30000);
}

// Check single price
async function checkPrice() {
    const symbol = document.getElementById('symbol-input').value.toUpperCase();
    if (!symbol) return;

    showLoading('price-result');
    
    try {
        const response = await fetch(`${API_URL}/price/${symbol}`);
        const data = await response.json();
        
        if (data.error) {
            showError('price-result', data.error);
        } else {
            displayPrice(data);
        }
    } catch (error) {
        showError('price-result', 'Error fetching price');
    }
}

function displayPrice(data) {
    const resultDiv = document.getElementById('price-result');
    const changeClass = data.change >= 0 ? 'positive' : 'negative';
    
    resultDiv.innerHTML = `
        <div style="font-size: 1.2em; font-weight: bold;">${data.symbol}</div>
        <div style="font-size: 2em; color: #333;">$${data.price}</div>
        <div style="color: ${data.change >= 0 ? '#48bb78' : '#f56565'};">
            ${data.change >= 0 ? '▲' : '▼'} ${Math.abs(data.change)}%
        </div>
        <div style="font-size: 0.9em; color: #666;">
            Volume: ${data.volume.toLocaleString()}<br>
            ${new Date(data.timestamp).toLocaleString()}
        </div>
    `;
}

// Create alert
async function createAlert() {
    const alertData = {
        user_id: USER_ID,
        symbol: document.getElementById('alert-symbol').value.toUpperCase(),
        alert_type: document.getElementById('alert-type').value,
        threshold: parseFloat(document.getElementById('threshold').value),
        condition: document.getElementById('condition').value,
        notification_method: document.getElementById('notification-method').value,
        contact: document.getElementById('contact').value
    };

    try {
        const response = await fetch(`${API_URL}/alerts`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(alertData)
        });

        const result = await response.json();
        
        if (result.id) {
            showToast('Alert created successfully', 'success');
            document.getElementById('alert-form').reset();
            loadAlerts();
        }
    } catch (error) {
        showToast('Error creating alert', 'error');
    }
}

// Load user alerts
async function loadAlerts() {
    try {
        const response = await fetch(`${API_URL}/alerts/${USER_ID}`);
        const alerts = await response.json();
        
        displayAlerts(alerts);
    } catch (error) {
        console.error('Error loading alerts:', error);
    }
}

function displayAlerts(alerts) {
    const container = document.getElementById('alerts-list');
    
    if (alerts.length === 0) {
        container.innerHTML = '<p style="color: #666;">No alerts created yet</p>';
        return;
    }
    
    container.innerHTML = alerts.map(alert => `
        <div class="alert-item ${alert.active ? 'active' : 'inactive'}" data-id="${alert.id}">
            <div class="alert-header">
                <span class="alert-symbol">${alert.symbol}</span>
                <span class="alert-badge ${alert.active ? 'badge-active' : 'badge-inactive'}">
                    ${alert.active ? 'Active' : 'Inactive'}
                </span>
            </div>
            <div class="alert-details">
                <div><strong>Type:</strong> ${alert.alert_type}</div>
                <div><strong>Condition:</strong> ${alert.condition} $${alert.threshold}</div>
                <div><strong>Notify via:</strong> ${alert.notification_method}</div>
                <div><strong>Triggered:</strong> ${alert.triggered_count} times</div>
                ${alert.last_triggered ? `<div><strong>Last:</strong> ${new Date(alert.last_triggered).toLocaleString()}</div>` : ''}
            </div>
            <div class="alert-actions">
                <button onclick="toggleAlert(${alert.id}, ${!alert.active})" class="small">
                    ${alert.active ? 'Deactivate' : 'Activate'}
                </button>
                <button onclick="deleteAlert(${alert.id})" class="small" style="background: #f56565;">Delete</button>
            </div>
        </div>
    `).join('');
}

// Toggle alert
async function toggleAlert(alertId, active) {
    try {
        const response = await fetch(`${API_URL}/alerts/${alertId}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ active })
        });

        if (response.ok) {
            showToast(`Alert ${active ? 'activated' : 'deactivated'}`, 'success');
            loadAlerts();
        }
    } catch (error) {
        showToast('Error updating alert', 'error');
    }
}

// Delete alert
async function deleteAlert(alertId) {
    if (!confirm('Are you sure you want to delete this alert?')) return;
    
    try {
        const response = await fetch(`${API_URL}/alerts/${alertId}`, {
            method: 'DELETE'
        });

        if (response.ok) {
            showToast('Alert deleted', 'success');
            loadAlerts();
        }
    } catch (error) {
        showToast('Error deleting alert', 'error');
    }
}

// Watchlist functions
async function addToWatchlist() {
    const symbol = document.getElementById('watchlist-symbol').value.toUpperCase();
    if (!symbol) return;
    
    const watchlist = JSON.parse(localStorage.getItem('watchlist') || '[]');
    
    if (!watchlist.includes(symbol)) {
        watchlist.push(symbol);
        localStorage.setItem('watchlist', JSON.stringify(watchlist));
        
        document.getElementById('watchlist-symbol').value = '';
        loadWatchlist();
        
        // Subscribe to real-time updates
        socket.emit('subscribe', { symbols: [symbol] });
    }
}

function loadWatchlist() {
    const watchlist = JSON.parse(localStorage.getItem('watchlist') || '[]');
    const container = document.getElementById('watchlist-items');
    
    if (watchlist.length === 0) {
        container.innerHTML = '<p style="color: #666;">No symbols in watchlist</p>';
        return;
    }
    
    container.innerHTML = watchlist.map(symbol => `
        <div class="watchlist-item" data-symbol="${symbol}" onclick="checkWatchlistPrice('${symbol}')">
            ${symbol}
            <div class="watchlist-price" id="price-${symbol}">-</div>
        </div>
    `).join('');
    
    // Load initial prices
    refreshPrices(watchlist);
}

async function checkWatchlistPrice(symbol) {
    document.getElementById('symbol-input').value = symbol;
    checkPrice();
}

async function refreshPrices(symbols) {
    try {
        const response = await fetch(`${API_URL}/prices`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ symbols })
        });
        
        const prices = await response.json();
        
        symbols.forEach(symbol => {
            const priceElement = document.getElementById(`price-${symbol}`);
            if (priceElement && prices[symbol]) {
                priceElement.textContent = `$${prices[symbol].price}`;
            }
        });
    } catch (error) {
        console.error('Error refreshing prices:', error);
    }
}

// Chart functions
async function loadChart() {
    const symbol = document.getElementById('chart-symbol').value.toUpperCase();
    const period = document.getElementById('chart-period').value;
    
    try {
        const response = await fetch(`${API_URL}/historical/${symbol}?period=${period}`);
        const data = await response.json();
        
        if (data.error) {
            showToast(data.error, 'error');
            return;
        }
        
        displayChart(data, symbol);
    } catch (error) {
        showToast('Error loading chart', 'error');
    }
}

let chart = null;

function displayChart(data, symbol) {
    const ctx = document.getElementById('priceChart').getContext('2d');
    
    if (chart) {
        chart.destroy();
    }
    
    const dates = data.map(item => new Date(item.Date).toLocaleDateString());
    const prices = data.map(item => item.Close);
    
    chart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: dates,
            datasets: [{
                label: `${symbol} Price`,
                data: prices,
                borderColor: '#667eea',
                backgroundColor: 'rgba(102, 126, 234, 0.1)',
                borderWidth: 2,
                pointRadius: 1,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true,
                    position: 'top'
                }
            },
            scales: {
                y: {
                    beginAtZero: false,
                    ticks: {
                        callback: function(value) {
                            return '$' + value;
                        }
                    }
                }
            }
        }
    });
}

// Helper functions
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.remove();
    }, 3000);
}

function showLoading(elementId) {
    document.getElementById(elementId).innerHTML = '<div class="loading"></div>';
}

function showError(elementId, message) {
    document.getElementById(elementId).innerHTML = `<p style="color: #f56565;">${message}</p>`;
}

function updatePriceDisplay(data) {
    const priceElement = document.getElementById(`price-${data.symbol}`);
    if (priceElement) {
        priceElement.textContent = `$${data.price}`;
    }
}

// Initial chart load
loadChart();