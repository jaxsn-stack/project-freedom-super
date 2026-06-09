import React, { useState, useEffect } from 'react';
import StatisticsChart from '../components/StatisticsChart';
import lotteryAPI from '../services/api.js';

export const StatisticsPage = () => {
  const [mainStats, setMainStats] = useState([]);
  const [bonusStats, setBonusStats] = useState([]);
  const [totalDraws, setTotalDraws] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchStatistics();
  }, []);

  const fetchStatistics = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await lotteryAPI.getStatistics();
      setMainStats(data.main_numbers || []);
      setBonusStats(data.bonus_numbers || []);
      setTotalDraws(data.total_draws || 0);
    } catch (err) {
      setError('Failed to load statistics');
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
          📈 Number Statistics
        </h1>
        <p className="text-gray-600">
          Historical frequency analysis from {totalDraws} draws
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
      {!loading && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <StatisticsChart
            data={mainStats}
            title="Main Numbers Frequency"
            type="bar"
          />
          <StatisticsChart
            data={bonusStats}
            title="Bonus Ball Frequency"
            type="bar"
          />
        </div>
      )}

      {/* Summary Stats */}
      {!loading && totalDraws > 0 && (
        <div className="mt-8 bg-lottery-secondary text-white rounded-lg p-6">
          <h2 className="text-2xl font-bold mb-4">Summary</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <p className="text-sm opacity-80">Total Historical Draws</p>
              <p className="text-3xl font-bold">{totalDraws}</p>
            </div>
            <div>
              <p className="text-sm opacity-80">Main Numbers Tracked</p>
              <p className="text-3xl font-bold">{mainStats.length}</p>
            </div>
            <div>
              <p className="text-sm opacity-80">Bonus Numbers Tracked</p>
              <p className="text-3xl font-bold">{bonusStats.length}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default StatisticsPage;
