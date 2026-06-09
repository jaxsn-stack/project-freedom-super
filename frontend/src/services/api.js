import axios from 'axios';

const API_BASE_URL = 'http://localhost:8001/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add token to requests if available
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('authToken');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const lotteryAPI = {
  // Authentication endpoints
  register: async (username, email, password) => {
    try {
      const response = await api.post('/auth/register', { username, email, password });
      return response.data;
    } catch (error) {
      console.error('Error registering:', error);
      throw error;
    }
  },

  login: async (username, password) => {
    try {
      const response = await api.post('/auth/login', { username, password });
      return response.data;
    } catch (error) {
      console.error('Error logging in:', error);
      throw error;
    }
  },

  getCurrentUser: async () => {
    try {
      const response = await api.get('/auth/me');
      return response.data;
    } catch (error) {
      console.error('Error fetching current user:', error);
      throw error;
    }
  },

  // Predictions endpoints
  getLatestPredictions: async () => {
    try {
      const response = await api.get('/predictions/latest');
      return response.data;
    } catch (error) {
      console.error('Error fetching latest predictions:', error);
      throw error;
    }
  },

  getPredictionsByRun: async (runId) => {
    try {
      const response = await api.get(`/predictions/${runId}`);
      return response.data;
    } catch (error) {
      console.error(`Error fetching predictions from run ${runId}:`, error);
      throw error;
    }
  },

  // History endpoints
  getPredictionHistory: async () => {
    try {
      const response = await api.get('/predictions/history');
      return response.data;
    } catch (error) {
      console.error('Error fetching prediction history:', error);
      throw error;
    }
  },

  // Statistics endpoints
  getStatistics: async () => {
    try {
      const response = await api.get('/statistics');
      return response.data;
    } catch (error) {
      console.error('Error fetching statistics:', error);
      throw error;
    }
  },

  // Comparison endpoints
  getComparison: async () => {
    try {
      const response = await api.get('/comparison');
      return response.data;
    } catch (error) {
      console.error('Error fetching comparison:', error);
      throw error;
    }
  },

  // Export endpoints
  generateExport: async (exportType, predictionRunId = null, includeStats = false) => {
    try {
      const response = await api.post('/exports/generate', {
        export_type: exportType,
        prediction_run_id: predictionRunId,
        include_stats: includeStats
      });
      return response.data;
    } catch (error) {
      console.error('Error generating export:', error);
      throw error;
    }
  },

  downloadExport: async (exportId) => {
    try {
      const response = await api.get(`/exports/${exportId}/download`, {
        responseType: 'blob'
      });
      return response.data;
    } catch (error) {
      console.error('Error downloading export:', error);
      throw error;
    }
  },

  // Saved predictions endpoints
  savePrediction: async (predictionId) => {
    try {
      const response = await api.post(`/saved-predictions/${predictionId}`);
      return response.data;
    } catch (error) {
      console.error('Error saving prediction:', error);
      throw error;
    }
  },

  getSavedPredictions: async () => {
    try {
      const response = await api.get('/saved-predictions');
      return response.data;
    } catch (error) {
      console.error('Error fetching saved predictions:', error);
      throw error;
    }
  },

  // Real-time prediction generation
  generateNewPredictions: async (algorithm = 'ensemble', numPredictions = 24) => {
    try {
      const response = await api.post('/predictions/generate', {
        algorithm,
        num_predictions: numPredictions
      });
      return response.data;
    } catch (error) {
      console.error('Error generating predictions:', error);
      throw error;
    }
  },

  // Health check
  healthCheck: async () => {
    try {
      const response = await api.get('/health');
      return response.data;
    } catch (error) {
      console.error('Error checking health:', error);
      throw error;
    }
  }
};

export default lotteryAPI;
