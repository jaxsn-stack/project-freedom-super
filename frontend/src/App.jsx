import React, { useState, useEffect, useContext } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, AuthContext } from './contexts/AuthContext';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import PredictionsPage from './pages/PredictionsPage';
import StatisticsPage from './pages/StatisticsPage';
import HistoryPage from './pages/HistoryPage';
import { lotteryAPI } from './services/api';

// Main App Content (must be inside AuthProvider and Router)
function AppContent() {
  const [currentPage, setCurrentPage] = useState('predictions');
  const [aapiReady, setApiReady] = useState(false);
  const [apiError, setApiError] = useState(false);
  const [darkMode, setDarkMode] = useState(() => {
    // Check localStorage for dark mode preference
    const saved = localStorage.getItem('darkMode');
    return saved ? JSON.parse(saved) : true; // Default to dark mode
  });

  const { user, logout } = useContext(AuthContext);

  useEffect(() => {
    // Apply dark mode class to document
    if (darkMode) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    localStorage.setItem('darkMode', JSON.stringify(darkMode));
  }, [darkMode]);

  useEffect(() => {
    // Check if API is ready on mount
    checkAPI();
    const interval = setInterval(checkAPI, 5000);
    return () => clearInterval(interval);
  }, []);

  const checkAPI = async () => {
    try {
      await lotteryAPI.healthCheck();
      setApiReady(true);
      setApiError(false);
    } catch (err) {
      setApiReady(false);
      setApiError(true);
    }
  };

  const handleLogout = () => {
    logout();
  };

  // If not logged in, redirect to login
 /*  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="*" element={<Navigate to="/login" />} />
      </Routes>
    );
  } */

  // Logged in - show main app
  return (
    <div className={darkMode ? 'dark' : ''}>
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 transition-colors duration-200">
        {/* Navigation */}
        <nav className="bg-gray-800 dark:bg-black text-white shadow-lg border-b border-orange-500">
          <div className="max-w-7xl mx-auto px-4 py-4">
            <div className="flex justify-between items-center mb-4">
              <h1 className="text-2xl font-bold">🎰 LotteryPro</h1>
              
              <div className="flex items-center gap-4">
                {/* API Status */}
                <div className="flex items-center gap-2">
                  {apiError && (
                    <div className="text-yellow-300 text-sm font-semibold flex items-center gap-1">
                      <span className="w-2 h-2 bg-yellow-300 rounded-full animate-pulse"></span>
                      Connecting...
                    </div>
                  )}
                  {apiReady && (
                    <div className="text-green-300 text-sm font-semibold flex items-center gap-1">
                      <span className="w-2 h-2 bg-green-300 rounded-full"></span>
                      Connected
                    </div>
                  )}
                </div>

                {/* Dark Mode Toggle */}
                <button
                  onClick={() => setDarkMode(!darkMode)}
                  className="p-2 rounded-lg bg-gray-700 dark:bg-gray-800 hover:bg-gray-600 dark:hover:bg-gray-700 transition"
                  title="Toggle dark mode"
                >
                  {darkMode ? '☀️' : '🌙'}
                </button>

                {/* User Menu */}
                <div className="flex items-center gap-3 border-l border-gray-700 pl-4">
                  <span className="text-sm">👤 {user?.username}</span>
                  <button
                    onClick={handleLogout}
                    className="px-3 py-1 rounded-lg bg-red-600 hover:bg-red-700 text-sm font-semibold transition"
                  >
                    Logout
                  </button>
                </div>
              </div>
            </div>

            {/* Nav Buttons */}
            <div className="flex gap-2 flex-wrap">
              <button
                onClick={() => setCurrentPage('predictions')}
                className={`px-4 py-2 rounded-lg font-semibold transition ${
                  currentPage === 'predictions'
                    ? 'bg-orange-500 text-white shadow-lg shadow-orange-500/50'
                    : 'bg-gray-700 dark:bg-gray-800 text-gray-200 hover:bg-gray-600 dark:hover:bg-gray-700'
                }`}
              >
                🎨 Predictions
              </button>
              <button
                onClick={() => setCurrentPage('statistics')}
                className={`px-4 py-2 rounded-lg font-semibold transition ${
                  currentPage === 'statistics'
                    ? 'bg-orange-500 text-white shadow-lg shadow-orange-500/50'
                    : 'bg-gray-700 dark:bg-gray-800 text-gray-200 hover:bg-gray-600 dark:hover:bg-gray-700'
                }`}
              >
                📈 Statistics
              </button>
              <button
                onClick={() => setCurrentPage('history')}
                className={`px-4 py-2 rounded-lg font-semibold transition ${
                  currentPage === 'history'
                    ? 'bg-orange-500 text-white shadow-lg shadow-orange-500/50'
                    : 'bg-gray-700 dark:bg-gray-800 text-gray-200 hover:bg-gray-600 dark:hover:bg-gray-700'
                }`}
              >
                🔍 History
              </button>
            </div>
          </div>
        </nav>

        {/* API Error Banner */}
        {apiError && (
          <div className="bg-yellow-50 dark:bg-yellow-900/20 border-b-4 border-yellow-400 p-4">
            <div className="max-w-7xl mx-auto">
              <p className="text-yellow-900 dark:text-yellow-300 font-semibold">
                ⚠️ Backend API is not responding. Please start the backend server:
              </p>
              <p className="text-yellow-800 dark:text-yellow-400 text-sm mt-2">
                <code className="bg-yellow-100 dark:bg-yellow-900/50 px-2 py-1 rounded">
                  cd backend && python -m uvicorn app.main:app --reload
                </code>
              </p>
            </div>
          </div>
        )}

        {/* Page Content */}
        <div className="max-w-7xl mx-auto px-4 py-8">
          {currentPage === 'predictions' && <PredictionsPage />}
          {currentPage === 'statistics' && <StatisticsPage />}
          {currentPage === 'history' && <HistoryPage />}
        </div>

        {/* Footer */}
        <footer className="bg-gray-800 dark:bg-black text-white mt-12 py-6 border-t border-gray-700">
          <div className="max-w-7xl mx-auto px-4 text-center">
            <p className="text-sm opacity-80">
              LotteryPro • Professional Lottery Prediction Platform
            </p>
          </div>
        </footer>
      </div>
    </div>
  );
}

// Main App with providers
function App() {
  return (
    <Router>
      <AuthProvider>
        <AppContent />
      </AuthProvider>
    </Router>
  );
}

export default App;
