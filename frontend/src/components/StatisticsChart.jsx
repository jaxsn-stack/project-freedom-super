import React from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';

export const StatisticsChart = ({ data, title, type = 'bar' }) => {
  const COLORS = ['#FF6B35', '#004E89', '#FFC300', '#1a1a1a', '#00A86B', '#FF5733'];

  if (!data || data.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 bg-gray-50 rounded-lg">
        <p className="text-gray-500">No data available</p>
      </div>
    );
  }

  return (
    <div className="w-full bg-white p-4 rounded-lg shadow">
      <h3 className="text-lg font-bold text-lottery-secondary mb-4">{title}</h3>
      
      {type === 'bar' ? (
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="number" />
            <YAxis />
            <Tooltip formatter={(value) => value} />
            <Legend />
            <Bar dataKey="frequency" fill="#FF6B35" name="Frequency" />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <ResponsiveContainer width="100%" height={300}>
          <PieChart>
            <Pie
              data={data}
              dataKey="frequency"
              nameKey="number"
              cx="50%"
              cy="50%"
              outerRadius={100}
              label
            >
              {data.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip formatter={(value) => value} />
          </PieChart>
        </ResponsiveContainer>
      )}

      {/* Data Table */}
      <div className="mt-6 overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b-2 border-gray-300">
              <th className="px-2 py-2 text-left font-semibold">Number</th>
              <th className="px-2 py-2 text-right font-semibold">Frequency</th>
              <th className="px-2 py-2 text-right font-semibold">%</th>
            </tr>
          </thead>
          <tbody>
            {data.map((item, idx) => (
              <tr key={idx} className={idx % 2 === 0 ? 'bg-gray-50' : 'bg-white'}>
                <td className="px-2 py-2 font-mono font-bold text-lottery-primary">
                  {String(item.number).padStart(2, '0')}
                </td>
                <td className="px-2 py-2 text-right">{item.frequency}</td>
                <td className="px-2 py-2 text-right text-gray-600">
                  {item.percentage?.toFixed(1)}%
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default StatisticsChart;
