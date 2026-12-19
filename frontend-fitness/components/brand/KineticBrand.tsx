import logo from '@/app/assets/final_version.jpg';
import Image from 'next/image';

export default function KineticBrand({ size = 'md' }: { size?: 'sm' | 'md' | 'lg' }) {
  const sizes = {
    sm: { width: 132 },
    md: { width: 150 },
    lg: { width: 300 },
  };
  const current = sizes[size];

  return (
    <span style={{ display: 'inline-flex', width: current.width, flexShrink: 0 }}>
      <Image
        src={logo}
        alt="KINETIC METHOD"
        sizes={`${current.width}px`}
        style={{ display: 'block', width: '100%', height: 'auto' }}
      />
    </span>
  );
}
