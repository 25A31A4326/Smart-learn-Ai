import React, { useRef } from 'react';

export default function CodeEditorBox({
  value,
  onChange,
  language = 'python',
  errorLine = null,
  readOnly = false,
  heightClass = 'h-72 sm:h-80',
}) {
  const gutterRef = useRef(null);
  const textareaRef = useRef(null);

  const lines = String(value || '').split('\n');
  const lineCount = Math.max(12, lines.length);

  const syncScroll = () => {
    if (gutterRef.current && textareaRef.current) {
      gutterRef.current.scrollTop = textareaRef.current.scrollTop;
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Tab') {
      e.preventDefault();
      const el = e.target;
      const start = el.selectionStart;
      const end = el.selectionEnd;
      const indent = '    ';
      const updated = value.slice(0, start) + indent + value.slice(end);
      onChange(updated);
      requestAnimationFrame(() => {
        el.selectionStart = start + indent.length;
        el.selectionEnd = start + indent.length;
      });
    }
  };

  return (
    <div
      className={`rounded-xl border border-[#2F4459] bg-[#1C2A39] overflow-hidden flex ${heightClass} font-mono text-xs sm:text-[13px]`}
      aria-label={`${language} code editor`}
    >
      {/* Line numbers gutter */}
      <div
        ref={gutterRef}
        className="w-11 shrink-0 overflow-hidden bg-[#16222F] border-r border-[#2C3F53] py-3 select-none text-right pr-2.5 text-[#7F98B0]"
      >
        {Array.from({ length: lineCount }, (_, idx) => {
          const ln = idx + 1;
          const isErr = errorLine && Number(errorLine) === ln;
          return (
            <div
              key={ln}
              className={`leading-6 h-6 ${isErr ? 'text-rose-300 font-bold bg-rose-500/20 -mr-2.5 pr-2.5' : ''}`}
            >
              {ln}
            </div>
          );
        })}
      </div>

      {/* Editable monospace textarea */}
      <textarea
        ref={textareaRef}
        value={value}
        readOnly={readOnly}
        spellCheck={false}
        autoCapitalize="off"
        autoComplete="off"
        autoCorrect="off"
        onScroll={syncScroll}
        onKeyDown={handleKeyDown}
        onChange={(e) => onChange(e.target.value)}
        placeholder={`Write your ${language} solution here...`}
        className="flex-1 w-full bg-transparent text-[#EEF4FA] placeholder-[#6B859E] p-3 leading-6 outline-none resize-none overflow-auto whitespace-pre"
      />
    </div>
  );
}
