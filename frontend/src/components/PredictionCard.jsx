import React from 'react';
import LotteryBall from './LotteryBall';

export const PredictionCard = ({ prediction, rank = null, showDistance = true }) => {
  const numbers = [
    prediction.number_1,
    prediction.number_2,
    prediction.number_3,
    prediction.number_4,
    prediction.number_5
  ];

  return (
    <div className="bg-white rounded-lg shadow-md p-6 hover:shadow-lg transition-shadow">
      <div className="mb-4">
        <div className="flex justify-between items-center mb-3">
          <h3 className="text-lg font-bold text-lottery-secondary">
            {rank ? `Prediction #${rank}` : 'Prediction'}
          </h3>
          {showDistance && (
            <span className="bg-lottery-accent text-lottery-secondary px-3 py-1 rounded-full text-sm font-semibold">
              Distance: {prediction.distance.toFixed(3)}
            </span>
          )}
        </div>
      </div>

      {/* Main Numbers */}
      <div className="mb-6">
        <p className="text-gray-600 text-sm font-semibold mb-3">Main Numbers</p>
        <div className="flex gap-2 flex-wrap">
          {numbers.map((num, idx) => (
            <LotteryBall key={idx} number={num} size="md" />
          ))}
        </div>
      </div>

      {/* Bonus Ball */}
      <div className="mb-4">
        <p className="text-gray-600 text-sm font-semibold mb-3">Bonus Ball</p>
        <div className="flex gap-2">
          <LotteryBall number={prediction.bonus_ball} isBonus={true} size="md" />
        </div>
      </div>

      {/* Formatted Display */}
      {prediction.formatted_numbers && (
        <div className="pt-4 border-t border-gray-200">
          <p className="text-center text-gray-500 text-sm font-mono">
            {prediction.formatted_numbers}
          </p>
        </div>
      )}
    </div>
  );
};

export default PredictionCard;
