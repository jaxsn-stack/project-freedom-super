import React from 'react';

export const LotteryBall = ({ number, isBonus = false, size = 'md' }) => {
  const sizeClasses = {
    sm: 'w-10 h-10 text-xs',
    md: 'w-16 h-16 text-lg',
    lg: 'w-24 h-24 text-2xl'
  };

  const bgColor = isBonus 
    ? 'bg-yellow-400 text-yellow-900' 
    : 'bg-lottery-primary text-white';

  return (
    <div
      className={`
        ${sizeClasses[size]} 
        ${bgColor}
        rounded-full 
        flex 
        items-center 
        justify-center 
        font-bold 
        shadow-lg 
        transition-transform 
        hover:scale-110
        flex-shrink-0
      `}
    >
      {String(number).padStart(2, '0')}
    </div>
  );
};

export default LotteryBall;
