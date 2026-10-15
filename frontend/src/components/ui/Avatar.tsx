import React from 'react';

export interface AvatarProps {
  name: string;
  src?: string;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

const sizeStyles = {
  sm: 'w-7 h-7 text-xs',
  md: 'w-9 h-9 text-sm',
  lg: 'w-12 h-12 text-base',
};

/** Render a user or agent avatar with image support and pastel initials fallback. */
export function Avatar({
  name,
  src,
  size = 'md',
  className = '',
}: AvatarProps): React.ReactElement {
  // WHY: Initials fallback uses soft lilac background and lilac-deep accent for agent/user representation
  const initials = name
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div
      className={`relative inline-flex items-center justify-center rounded-pill font-mono font-medium overflow-hidden border border-line bg-lilac text-lilac-deep ${sizeStyles[size]} ${className}`}
      title={name}
    >
      {src ? (
        <img src={src} alt={name} className="w-full h-full object-cover" />
      ) : (
        <span>{initials}</span>
      )}
    </div>
  );
}

export default Avatar;
