import { useState } from 'react';
import { BoxSelect } from 'lucide-react';

export default function BrandLogo({ size = 32, className = '' }) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <span
        className={className}
        style={{ width: size, height: size, display: 'inline-grid', placeItems: 'center', borderRadius: 8, background: 'var(--accent-blue)', color: '#fff', flexShrink: 0 }}
      >
        <BoxSelect size={Math.round(size * 0.55)} />
      </span>
    );
  }

  // The mark is wider than tall, so size it by height and let width follow.
  return (
    <img
      src="/logo-mark.png"
      alt="Assimilate Vision"
      height={size}
      className={className}
      style={{ height: size, width: 'auto', flexShrink: 0, display: 'block' }}
      onError={() => setFailed(true)}
    />
  );
}
