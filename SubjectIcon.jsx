import React from 'react';
import {
  Database,
  Network,
  Code2,
  Cpu,
  Globe,
  Brain,
  Wifi,
  HardDrive,
  Terminal,
  BookOpen,
  Layers,
} from 'lucide-react';

function PythonLogo({ className = 'w-6 h-6' }) {
  return (
    <svg viewBox="0 0 110 110" className={className} aria-hidden="true">
      <path
        d="M54.6 10c-22.4 0-21 9.7-21 9.7l.03 10.05h21.4v3.02H25.1S10 31.1 10 54.4c0 23.3 13.15 22.45 13.15 22.45H31v-10.8s-.42-13.15 12.95-13.15h22.3s12.55.2 12.55-12.1V22.45S80.7 10 54.6 10zm-12.4 7.25a4.05 4.05 0 1 1 0 8.1 4.05 4.05 0 0 1 0-8.1z"
        fill="#3776AB"
      />
      <path
        d="M55.4 100c22.4 0 21-9.7 21-9.7l-.03-10.05h-21.4v-3.02h29.93S100 78.9 100 55.6c0-23.3-13.15-22.45-13.15-22.45H79v10.8s.42 13.15-12.95 13.15h-22.3s-12.55-.2-12.55 12.1v18.35S29.3 100 55.4 100zm12.4-7.25a4.05 4.05 0 1 1 0-8.1 4.05 4.05 0 0 1 0 8.1z"
        fill="#D4A62A"
      />
    </svg>
  );
}

function JavaScriptLogo({ className = 'w-6 h-6' }) {
  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden="true">
      <rect x="2" y="2" width="44" height="44" rx="7" fill="#E8CA3B" />
      <path
        d="M25.7 36.2c1.1 1.8 2.6 3.1 5.2 3.1 2.2 0 3.6-1.1 3.6-2.6 0-1.8-1.4-2.5-3.8-3.5l-1.3-.6c-3.8-1.6-6.3-3.6-6.3-7.9 0-3.9 3-6.9 7.7-6.9 3.3 0 5.7 1.2 7.4 4.2l-4.1 2.6c-.9-1.6-1.9-2.2-3.4-2.2-1.5 0-2.5 1-2.5 2.2 0 1.6 1 2.2 3.2 3.2l1.3.6c4.5 1.9 7 3.9 7 8.3 0 4.7-3.7 7.3-8.7 7.3-4.9 0-8-2.3-9.5-5.3l4.2-2.5zm-16 .5c.8 1.4 1.5 2.6 3.3 2.6 1.7 0 2.7-.7 2.7-3.2V18.3h5.1v17.9c0 5.4-3.2 7.9-7.8 7.9-4.2 0-6.6-2.2-7.9-4.8l4.6-2.6z"
        fill="#263B50"
      />
    </svg>
  );
}

export default function SubjectIcon({ name = '', slug = '', className = 'w-5 h-5' }) {
  const key = `${slug} ${name}`.toLowerCase();

  if (key.includes('python')) {
    return <PythonLogo className={className} />;
  }
  if (key.includes('javascript') || slug === 'js') {
    return <JavaScriptLogo className={className} />;
  }
  if (key.includes('dbms') || key.includes('database') || key.includes('sql')) {
    return <Database className={`${className} text-[#3C6487]`} />;
  }
  if (key.includes('data structure') || key.includes('algorithm')) {
    return <Network className={`${className} text-[#3C6487]`} />;
  }
  if (key.includes('java') && !key.includes('javascript')) {
    return <Code2 className={`${className} text-[#526E88]`} />;
  }
  if (key.includes('c++') || key.includes('cpp') || key.includes('c programming')) {
    return <Terminal className={`${className} text-[#526E88]`} />;
  }
  if (key.includes('web')) {
    return <Globe className={`${className} text-[#526E88]`} />;
  }
  if (key.includes('machine learning') || key.includes('artificial intelligence')) {
    return <Brain className={`${className} text-[#526E88]`} />;
  }
  if (key.includes('network')) {
    return <Wifi className={`${className} text-[#526E88]`} />;
  }
  if (key.includes('operating system')) {
    return <HardDrive className={`${className} text-[#526E88]`} />;
  }
  if (key.includes('cpu') || key.includes('hardware')) {
    return <Cpu className={`${className} text-[#526E88]`} />;
  }
  if (key.includes('custom')) {
    return <Layers className={`${className} text-[#526E88]`} />;
  }
  return <BookOpen className={`${className} text-[#526E88]`} />;
}
