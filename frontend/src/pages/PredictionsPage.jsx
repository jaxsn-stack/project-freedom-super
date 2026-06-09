import React, { useState, useEffect } from 'react';
import PredictionCard from '../components/PredictionCard';
import PredictionTable from '../components/PredictionTable';
import { lotteryAPI } from '../services/api';

export const PredictionsPage = () => {
  const [predictions, setPredictions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [viewMode, setViewMode] = useState('cards');
  const [history, setHistory] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [generating, setGenerating] = useState(false);

  useEffect(() => {
    fetchPredictions();
    fetchHistory();
  }, []);

  const fetchPredictions = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await lotteryAPI.getLatestPredictions();
      setPredictions(data.predictions || []);
    } catch (err) {
      setError('Failed to load predictions. Make sure the backend is running.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const fetchHistory = async () => {
    try {
      const data = await lotteryAPI.getPredictionHistory();
      setHistory(data.records || []);
      if (data.records && data.records.length > 0) {
        setSelectedFile(data.records[0].filename);
      }
    } catch (err) {
      console.error('Failed to load history:', err);
    }
  };

  const handleFileSelect = async (filename) => {
    try {
      setLoading(true);
      setSelectedFile(filename);
      const data = await lotteryAPI.getPredictionsByRun(filename);
      setPredictions(data.predictions || []);
    } catch (err) {
      setError(`Failed to load predictions`);
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async (format) => {
    try {
      setExporting(true);
      const result = await lotteryAPI.generateExport(format, selectedFile, true);
      const file = await lotteryAPI.downloadExport(result.export_id);
      const url = window.URL.createObjectURL(file);
      const a = document.createElement('a');
      a.href = url;
      a.download = result.filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      alert('Export downloaded successfully!');
    } catch (err) {
      alert('Export failed: ' + err.message);
      console.error(err);
    } finally {
      setExporting(false);
    }
  };

  const handleGeneratePredictions = async () => {
    try {
      setGenerating(true);
      const result = await lotteryAPI.generateNewPredictions('ensemble', 24);
      setPredictions(result.predictions || []);
      fetchHistory();
      alert(`Generated ${result.total_count} new predictions!`);
    } catch (err) {
      alert('Prediction generation failed: ' + err.message);
      console.error(err);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-4xl font-bold text-gray-900 dark:text-white mb-2">
          🎰 Lottery Predictions
        </h1>
        <p className="text-gray-600 dark:text-gray-400">
          Top 24 predicted winning combinations
        </p>
      </div>

      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
                Prediction Run
              </label>
              <select
                value={selectedFile || ''}
                onChange={(e) => handleFileSelect(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white"
              >
                {history.map((record) => (
                  <option key={record.filename} value={record.filename}>
                    {record.filename} - {record.timestamp}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex gap-2">
              <button
                onClick={() => setViewMode('cards')}
                className={`flex-1 py-2 px-4 rounded-lg font-semibold ${
                  viewMode === 'cards'
                    ? 'bg-orange-500 text-white'
                    : 'bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-gray-200'
                }`}
              >
                🎨 Cards View
              </button>
              <button
                onClick={() => setViewMode('table')}
                className={`flex-1 py-2 px-4 rounded-lg font-semibold ${
                  viewMode === 'table'
                    ? 'bg-orange-500 text-white'
                    : 'bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-gray-200'
                }`}
              >
                📊 Table View
              </button>
            </div>
          </div>

          <div className="space-y-4">
            <div>
              <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
                Export Predictions
              </label>
              <div className="flex gap-2">
                <button
                  onClick={() => handleExport('excel')}
                  disabled={exporting}
                  className="flex-1 bg-green-600 hover:bg-green-700 text-white font-semibold py-2 px-4 rounded-lg"
                >
                  📊 Excel
                </button>
                <button
                  onClick={() => handleExport('pdf')}
                  disabled={exporting}
                  className="flex-1 bg-red-600 hover:bg-red-700 text-white font-semibold py-2 px-4 rounded-lg"
                >
                  📄 PDF
                </button>
              </div>
            </div>

            <button
              onClick={handleGeneratePredictions}
              disabled={generating}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 px-4 rounded-lg"
            >
              ⚡ Generate Top 24
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700 rounded-lg p-4 mb-6 text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {loading && (
        <div className="flex justify-center items-center h-64">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-orange-500"></div>
        </div>
      )}

      {!loading && predictions.length > 0 && (
        <>
          <div className="mb-4">
            <p className="text-gray-600 dark:text-gray-400 font-semibold">
              Showing {predictions.length} predictions
            </p>
          </div>

          {viewMode === 'cards' ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {predictions.map((pred, idx) => (
                <PredictionCard
                  key={idx}
                  prediction={pred}
                  rank={pred.rank}
                  showDistance={true}
                />
              ))}
            </div>
          ) : (
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow-lg border border-gray-200 dark:border-gray-700 overflow-hidden">
              <PredictionTable predictions={predictions} />
            </div>
          )}
        </>
      )}

      {!loading && predictions.length === 0 && !error && (
        <div className="text-center py-12">
          <p className="text-gray-500 dark:text-gray-400 text-lg">
            No predictions available
          </p>
        </div>
      )}
    </div>
  );
};

export default PredictionsPage;
