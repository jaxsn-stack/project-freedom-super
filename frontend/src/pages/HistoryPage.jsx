import React, { useState, useEffect } from 'react';
import lotteryAPI from '../services/api';

export const HistoryPage = () => {
  const [comparisons, setComparisons] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchComparison();
  }, []);

  const fetchComparison = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await lotteryAPI.getComparison();
      setComparisons(data.comparisons || []);
    } catch (err) {
      setError('Failed to load comparison data');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-4xl font-bold text-lottery-secondary mb-2">
          🔍 Predictions vs Actual Results
        </h1>
        <p className="text-gray-600">
          Compare historical predictions with actual lottery draws
        </p>
      </div>

      {/* Error State */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6 text-red-700">
          {error}
        </div>
      )}

      {/* Loading State */}
      {loading && (
        <div className="flex justify-center items-center h-64">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-lottery-primary"></div>
        </div>
      )}

      {/* Content */}
      {!loading && comparisons.length > 0 && (
        <div className="space-y-4">
          {comparisons.map((comp, idx) => (
            <div
              key={idx}
              className="bg-white rounded-lg shadow p-6 hover:shadow-lg transition"
            >
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-4">
                {/* Actual */}
                <div>
                  <p className="text-sm font-semibold text-gray-600 mb-2">
                    Actual Draw
                  </p>
                  <p className="text-lg font-mono font-bold text-lottery-secondary">
                    {comp.actual_numbers}
                  </p>
                  <p className="text-xs text-gray-500 mt-1">{comp.actual_date}</p>
                </div>

                {/* Prediction */}
                <div>
                  <p className="text-sm font-semibold text-gray-600 mb-2">
                    Closest Prediction
                  </p>
                  {comp.closest_prediction ? (
                    <>
                      <p className="text-lg font-mono font-bold text-lottery-primary">
                        {comp.closest_prediction}
                      </p>
                      <p className="text-xs text-gray-500 mt-1">
                        Distance: {comp.distance?.toFixed(3)}
                      </p>
                    </>
                  ) : (
                    <p className="text-gray-400">No prediction available</p>
                  )}
                </div>
              </div>

              {/* Match Score */}
              <div className="pt-4 border-t border-gray-200 grid grid-cols-2 gap-4">
                <div>
                  <span className="text-sm text-gray-600">Numbers Matched</span>
                  <p className="text-2xl font-bold text-lottery-primary">
                    {comp.matched_count}/5
                  </p>
                </div>
                <div>
                  <span className="text-sm text-gray-600">Bonus Matched</span>
                  <p className={`text-2xl font-bold ${
                    comp.bonus_matched 
                      ? 'text-lottery-accent' 
                      : 'text-gray-400'
                  }`}>
                    {comp.bonus_matched ? '✓' : '✗'}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {!loading && comparisons.length === 0 && !error && (
        <div className="text-center py-12">
          <p className="text-gray-500 text-lg">
            No comparison data available. Check that both predictions and historical data exist.
          </p>
        </div>
      )}
    </div>
  );
};

export default HistoryPage;
