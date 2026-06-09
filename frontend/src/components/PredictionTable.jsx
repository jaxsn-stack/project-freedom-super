import React from 'react';

export const PredictionTable = ({ predictions }) => {
  return (
    <div className="w-full overflow-x-auto">
      <table className="w-full border-collapse">
        <thead>
          <tr className="bg-lottery-secondary text-white">
            <th className="px-4 py-3 text-left font-semibold">Rank</th>
            <th className="px-4 py-3 text-left font-semibold">Numbers</th>
            <th className="px-4 py-3 text-center font-semibold">Bonus</th>
            <th className="px-4 py-3 text-right font-semibold">Distance</th>
          </tr>
        </thead>
        <tbody>
          {predictions.map((prediction, idx) => (
            <tr key={idx} className={idx % 2 === 0 ? 'bg-gray-50' : 'bg-white'}>
              <td className="px-4 py-3 font-bold text-lottery-primary">
                #{prediction.rank}
              </td>
              <td className="px-4 py-3 font-mono text-sm">
                <div className="flex gap-1">
                  {[
                    prediction.number_1,
                    prediction.number_2,
                    prediction.number_3,
                    prediction.number_4,
                    prediction.number_5
                  ].map((num, i) => (
                    <span
                      key={i}
                      className="inline-block w-8 h-8 bg-lottery-primary text-white rounded-full text-center leading-8 text-xs font-bold"
                    >
                      {String(num).padStart(2, '0')}
                    </span>
                  ))}
                </div>
              </td>
              <td className="px-4 py-3 text-center">
                <span className="inline-block w-8 h-8 bg-lottery-accent text-lottery-secondary rounded-full text-center leading-8 text-xs font-bold">
                  {prediction.bonus_ball}
                </span>
              </td>
              <td className="px-4 py-3 text-right">
                <span className="text-sm text-gray-600">
                  {prediction.distance.toFixed(3)}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default PredictionTable;
