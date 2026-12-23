import React, { useState } from 'react';
import { Check, Copy } from 'lucide-react';

function CodeBlock({ language, value }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="my-3 rounded-xl overflow-hidden border border-[#2F4459] bg-[#1F2E3D]">
      <div className="flex items-center justify-between px-3.5 py-2 bg-[#26384A] border-b border-[#344A60]">
        <span className="text-[11px] font-mono text-[#BFD0E0] uppercase tracking-wider">
          {language || 'code'}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#D6E3EF] hover:text-white sl-on-accent transition-colors"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-300" />
              <span className="text-emerald-200">Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" />
              <span>Copy code</span>
            </>
          )}
        </button>
      </div>
      <pre className="p-4 overflow-x-auto text-xs sm:text-[13px] leading-relaxed font-mono text-[#EEF4FA]">
        <code>{value}</code>
      </pre>
    </div>
  );
}

function renderInline(text, keyPrefix = 'in') {
  if (!text) return null;
  // Tokenize inline code, display/inline math, bold, italic, and markdown links safely
  const tokenRegex =
    /(`[^`\n]+`|\$\$[\s\S]+?\$\$|\$[^$\n]+?\$|\*\*[^*]+\*\*|\*[^*\n]+\*|\[[^\]]+\]\(https?:\/\/[^)\s]+\))/g;
  const parts = String(text).split(tokenRegex);

  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (!part) return null;
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={key}
          className="rounded-md bg-navy-900 border border-slate-700/70 px-1.5 py-0.5 text-[12px] font-mono text-brand-lavender"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('$$') && part.endsWith('$$')) {
      return (
        <span
          key={key}
          className="block my-2.5 rounded-xl bg-navy-900/90 border border-slate-800 px-4 py-2.5 text-center font-mono text-xs sm:text-sm text-brand-sky overflow-x-auto"
        >
          {part.slice(2, -2).trim()}
        </span>
      );
    }
    if (part.startsWith('$') && part.endsWith('$') && part.length > 2) {
      return (
        <span
          key={key}
          className="font-mono text-[13px] text-brand-sky bg-blue-500/10 px-1 py-0.5 rounded"
        >
          {part.slice(1, -1)}
        </span>
      );
    }
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={key} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('*') && part.endsWith('*')) {
      return (
        <em key={key} className="italic text-slate-100">
          {part.slice(1, -1)}
        </em>
      );
    }
    const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/);
    if (linkMatch) {
      return (
        <a
          key={key}
          href={linkMatch[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="text-brand-sky hover:underline"
        >
          {linkMatch[1]}
        </a>
      );
    }
    return <React.Fragment key={key}>{part}</React.Fragment>;
  });
}

function parseBlocks(markdown) {
  const lines = String(markdown || '').replace(/\r\n/g, '\n').split('\n');
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Fenced code block
    const fence = line.match(/^```(\w*)\s*$/);
    if (fence) {
      const lang = fence[1] || '';
      const codeLines = [];
      i += 1;
      while (i < lines.length && !lines[i].startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      i += 1; // skip closing fence
      blocks.push({ type: 'code', lang, value: codeLines.join('\n') });
      continue;
    }

    // Display math block $$ ... $$
    if (line.trim().startsWith('$$')) {
      const rest = line.trim().slice(2);
      if (rest.endsWith('$$') && rest.length >= 2) {
        blocks.push({ type: 'math', value: rest.slice(0, -2).trim() });
        i += 1;
        continue;
      }
      const mathLines = [rest];
      i += 1;
      while (i < lines.length && !lines[i].includes('$$')) {
        mathLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) {
        mathLines.push(lines[i].replace(/\$\$.*$/, ''));
        i += 1;
      }
      blocks.push({ type: 'math', value: mathLines.join('\n').trim() });
      continue;
    }

    // Blank line
    if (!line.trim()) {
      i += 1;
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(line.trim())) {
      blocks.push({ type: 'hr' });
      i += 1;
      continue;
    }

    // Heading
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      blocks.push({ type: 'heading', level: heading[1].length, text: heading[2] });
      i += 1;
      continue;
    }

    // Blockquote
    if (line.trim().startsWith('> ')) {
      const quoteLines = [];
      while (i < lines.length && lines[i].trim().startsWith('> ')) {
        quoteLines.push(lines[i].trim().slice(2));
        i += 1;
      }
      blocks.push({ type: 'blockquote', text: quoteLines.join(' ') });
      continue;
    }

    // Markdown Table
    if (
      line.includes('|') &&
      i + 1 < lines.length &&
      /^\s*\|?\s*[:\-]+\s*(\|\s*[:\-]+\s*)+\|?\s*$/.test(lines[i + 1])
    ) {
      const parseRow = (r) =>
        r
          .trim()
          .replace(/^\|/, '')
          .replace(/\|$/, '')
          .split('|')
          .map((c) => c.trim());
      const headers = parseRow(line);
      i += 2;
      const rows = [];
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) {
        rows.push(parseRow(lines[i]));
        i += 1;
      }
      blocks.push({ type: 'table', headers, rows });
      continue;
    }

    // Unordered list
    if (/^\s*[-*+]\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*+]\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ul', items });
      continue;
    }

    // Ordered list
    if (/^\s*\d+\.\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ol', items });
      continue;
    }

    // Paragraph
    const paraLines = [line];
    i += 1;
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].startsWith('```') &&
      !lines[i].trim().startsWith('$$') &&
      !/^(#{1,4})\s+/.test(lines[i]) &&
      !/^\s*[-*+]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i]) &&
      !lines[i].trim().startsWith('> ')
    ) {
      paraLines.push(lines[i]);
      i += 1;
    }
    blocks.push({ type: 'p', text: paraLines.join('\n') });
  }

  return blocks;
}

export default function ChatMarkdown({ content }) {
  const blocks = parseBlocks(content);
  return (
    <div className="sl-markdown text-sm text-slate-200 leading-relaxed break-words space-y-2.5">
      {blocks.map((block, idx) => {
        switch (block.type) {
          case 'code':
            return <CodeBlock key={idx} language={block.lang} value={block.value} />;
          case 'math':
            return (
              <div
                key={idx}
                className="my-2.5 rounded-xl bg-navy-900/90 border border-slate-800 px-4 py-3 text-center font-mono text-xs sm:text-sm text-brand-sky overflow-x-auto"
              >
                {block.value}
              </div>
            );
          case 'hr':
            return <hr key={idx} className="my-4 border-slate-800" />;
          case 'heading': {
            const cls =
              block.level === 1
                ? 'text-lg font-semibold text-white mt-4 mb-1.5 first:mt-0'
                : block.level === 2
                  ? 'text-base font-semibold text-white mt-3.5 mb-1.5 first:mt-0'
                  : 'text-sm font-semibold text-brand-lavender mt-3 mb-1 first:mt-0';
            return (
              <div key={idx} className={cls}>
                {renderInline(block.text, `h-${idx}`)}
              </div>
            );
          }
          case 'blockquote':
            return (
              <blockquote
                key={idx}
                className="border-l-2 border-brand-purple/60 pl-3.5 my-2 text-slate-300 italic"
              >
                {renderInline(block.text, `bq-${idx}`)}
              </blockquote>
            );
          case 'table':
            return (
              <div key={idx} className="my-3 overflow-x-auto rounded-xl border border-slate-700/80">
                <table className="w-full text-left text-xs sm:text-sm border-collapse">
                  <thead className="bg-navy-800 text-slate-200 border-b border-slate-700/80">
                    <tr>
                      {block.headers.map((h, hi) => (
                        <th key={hi} className="px-3.5 py-2.5 font-semibold text-white">
                          {renderInline(h, `th-${idx}-${hi}`)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {block.rows.map((row, ri) => (
                      <tr key={ri} className="border-t border-slate-800/80">
                        {row.map((cell, ci) => (
                          <td key={ci} className="px-3.5 py-2 text-slate-300">
                            {renderInline(cell, `td-${idx}-${ri}-${ci}`)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          case 'ul':
            return (
              <ul key={idx} className="list-disc pl-5 space-y-1 text-slate-200">
                {block.items.map((item, ii) => (
                  <li key={ii}>{renderInline(item, `ul-${idx}-${ii}`)}</li>
                ))}
              </ul>
            );
          case 'ol':
            return (
              <ol key={idx} className="list-decimal pl-5 space-y-1 text-slate-200">
                {block.items.map((item, ii) => (
                  <li key={ii}>{renderInline(item, `ol-${idx}-${ii}`)}</li>
                ))}
              </ol>
            );
          default:
            return (
              <p key={idx} className="whitespace-pre-line leading-relaxed">
                {renderInline(block.text, `p-${idx}`)}
              </p>
            );
        }
      })}
    </div>
  );
}
