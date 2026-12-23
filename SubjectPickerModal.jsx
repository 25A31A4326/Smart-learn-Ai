import React, { useState, useEffect, useRef } from 'react';
import {
  X,
  Plus,
  Check,
  Upload,
  FileText,
  Trash2,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  Loader2,
} from 'lucide-react';
import { api } from '../api';
import { StatusBadge } from './Badge';

export default function SubjectPickerModal({ open, onClose, onUpdated, initialTab = 'browse', editCustomId = null }) {
  const [tab, setTab] = useState(initialTab);
  const [builtIn, setBuiltIn] = useState([]);
  const [custom, setCustom] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');

  // Custom subject form
  const [customForm, setCustomForm] = useState({
    name: '',
    description: '',
    topics: '',
    knowledge_level: 'Beginner',
  });
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [activeCustom, setActiveCustom] = useState(null);
  const [activeDocs, setActiveDocs] = useState([]);
  const [processing, setProcessing] = useState(false);
  const replaceInputRef = useRef(null);
  const [replaceTargetDocId, setReplaceTargetDocId] = useState(null);

  const loadSubjects = async () => {
    setLoading(true);
    try {
      const data = await api.getSubjects();
      setBuiltIn(data.built_in || []);
      setCustom(data.custom || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadCustomDetail = async (id) => {
    try {
      const data = await api.getCustomSubject(id);
      setActiveCustom(data.subject);
      setActiveDocs(data.documents || []);
      setCustomForm({
        name: data.subject.name,
        description: data.subject.description,
        topics: (data.topics || []).map((t) => t.name).join('\n'),
        knowledge_level: data.subject.knowledge_level,
      });
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    if (!open) return;
    setError('');
    setInfoMsg('');
    loadSubjects();
    if (editCustomId) {
      setTab('other');
      loadCustomDetail(editCustomId);
    } else {
      setTab(initialTab);
      setActiveCustom(null);
      setActiveDocs([]);
      setSelectedFiles([]);
      setCustomForm({ name: '', description: '', topics: '', knowledge_level: 'Beginner' });
    }
  }, [open, initialTab, editCustomId]);

  if (!open) return null;

  const handleToggleBuiltIn = async (subjectId) => {
    try {
      await api.toggleSubject(subjectId);
      await loadSubjects();
      onUpdated?.();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreateOrUpdateCustom = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');
    setProcessing(true);
    try {
      let subjectId = activeCustom?.id;
      if (!subjectId) {
        const res = await api.createCustomSubject(customForm);
        subjectId = res.subject.id;
        setActiveCustom(res.subject);
        setInfoMsg(res.processing?.status_message || 'Custom subject created.');
      } else {
        const res = await api.updateCustomSubject(subjectId, customForm);
        setInfoMsg(res.processing?.status_message || 'Custom subject updated.');
      }

      if (selectedFiles.length > 0) {
        const up = await api.uploadCustomDocuments(subjectId, selectedFiles);
        setActiveDocs(up.documents || []);
        setSelectedFiles([]);
        if (up.rejected?.length) {
          setError(up.rejected.map((r) => `${r.filename}: ${r.reason}`).join(' | '));
        }
        setInfoMsg(up.processing?.status_message || 'Documents processed.');
      }

      await loadCustomDetail(subjectId);
      await loadSubjects();
      onUpdated?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  };

  const handleUploadMore = async (fileList, replaceDocId = null) => {
    if (!activeCustom?.id || !fileList?.length) return;
    setProcessing(true);
    setError('');
    setInfoMsg('');
    try {
      const up = await api.uploadCustomDocuments(activeCustom.id, fileList, replaceDocId);
      setActiveDocs(up.documents || []);
      if (up.rejected?.length) {
        setError(up.rejected.map((r) => `${r.filename}: ${r.reason}`).join(' | '));
      }
      setInfoMsg(up.processing?.status_message || 'Knowledge base updated.');
      await loadCustomDetail(activeCustom.id);
      await loadSubjects();
      onUpdated?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
      setReplaceTargetDocId(null);
    }
  };

  const handleRemoveDoc = async (docId) => {
    if (!activeCustom?.id) return;
    setProcessing(true);
    setError('');
    try {
      const res = await api.deleteCustomDocument(activeCustom.id, docId);
      setActiveDocs(res.documents || []);
      setInfoMsg(res.processing?.status_message || 'Document removed and knowledge base re-indexed.');
      await loadCustomDetail(activeCustom.id);
      await loadSubjects();
      onUpdated?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  };

  const handleDeleteCustomSubject = async (id) => {
    setProcessing(true);
    try {
      await api.deleteCustomSubject(id);
      setActiveCustom(null);
      setActiveDocs([]);
      await loadSubjects();
      onUpdated?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="sl-card w-full max-w-3xl max-h-[90vh] flex flex-col overflow-hidden shadow-soft">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-white">Manage Subjects & Custom Knowledge Base</h2>
            <p className="text-xs text-slate-400">Select built-in subjects or add any custom subject with uploaded study materials.</p>
          </div>
          <button onClick={onClose} className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-navy-700">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Mode Tabs */}
        <div className="px-6 pt-4 flex gap-2 border-b border-slate-800/80 pb-3">
          <button
            type="button"
            onClick={() => { setTab('browse'); setError(''); }}
            className={`px-4 py-2 rounded-xl text-xs font-medium transition ${
              tab === 'browse' ? 'bg-brand-violet text-white' : 'bg-navy-900 text-slate-400 hover:text-white'
            }`}
          >
            Built-in Subjects ({builtIn.length})
          </button>
          <button
            type="button"
            onClick={() => {
              setTab('other');
              setActiveCustom(null);
              setActiveDocs([]);
              setCustomForm({ name: '', description: '', topics: '', knowledge_level: 'Beginner' });
              setSelectedFiles([]);
              setError('');
              setInfoMsg('');
            }}
            className={`px-4 py-2 rounded-xl text-xs font-medium transition inline-flex items-center gap-1.5 ${
              tab === 'other' ? 'bg-brand-violet text-white' : 'bg-navy-900 text-slate-400 hover:text-white'
            }`}
          >
            <Plus className="w-3.5 h-3.5" /> Other (Custom Subject)
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="p-6 overflow-y-auto space-y-5 flex-1">
          {error && (
            <div className="flex items-start gap-2 rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-xs text-rose-200">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-rose-400" />
              <span>{error}</span>
            </div>
          )}
          {infoMsg && (
            <div className="flex items-start gap-2 rounded-xl bg-blue-500/10 border border-blue-500/30 px-4 py-3 text-xs text-blue-200">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-brand-sky" />
              <span>{infoMsg}</span>
            </div>
          )}

          {tab === 'browse' ? (
            <div className="space-y-5">
              {loading ? (
                <div className="py-12 flex items-center justify-center text-slate-400 gap-2 text-sm">
                  <Loader2 className="w-4 h-4 animate-spin" /> Loading subjects...
                </div>
              ) : (
                <>
                  <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                    {builtIn.map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => handleToggleBuiltIn(s.id)}
                        className={`text-left p-4 rounded-xl border transition-all flex flex-col justify-between gap-2 ${
                          s.enrolled
                            ? 'bg-brand-purple/15 border-brand-purple/50 text-white'
                            : 'bg-navy-900/70 border-slate-800 hover:border-slate-600 text-slate-300'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="font-semibold text-sm">{s.name}</span>
                          <span
                            className={`w-5 h-5 rounded-md flex items-center justify-center border shrink-0 ${
                              s.enrolled
                                ? 'bg-brand-violet border-brand-violet text-white'
                                : 'border-slate-700 bg-navy-800'
                            }`}
                          >
                            {s.enrolled && <Check className="w-3.5 h-3.5" />}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-400 line-clamp-2">{s.description}</p>
                        <p className="text-[11px] text-slate-500">{s.topic_count} topics · {s.question_count} questions</p>
                      </button>
                    ))}

                    {/* Built-in "Other" tile */}
                    <button
                      type="button"
                      onClick={() => {
                        setTab('other');
                        setActiveCustom(null);
                        setActiveDocs([]);
                        setCustomForm({ name: '', description: '', topics: '', knowledge_level: 'Beginner' });
                        setError('');
                        setInfoMsg('');
                      }}
                      className="text-left p-4 rounded-xl border border-dashed border-brand-purple/50 bg-brand-purple/5 hover:bg-brand-purple/15 transition-all flex flex-col items-center justify-center gap-1.5 min-h-[112px]"
                    >
                      <Plus className="w-5 h-5 text-brand-lavender" />
                      <span className="font-semibold text-sm text-brand-lavender">Other</span>
                      <span className="text-[11px] text-slate-400 text-center">Add custom subject & upload notes</span>
                    </button>
                  </div>

                  {custom.length > 0 && (
                    <div className="pt-3 border-t border-slate-800 space-y-3">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Your Saved Custom Subjects</h3>
                      <div className="grid sm:grid-cols-2 gap-3">
                        {custom.map((cs) => (
                          <div key={cs.id} className="rounded-xl bg-navy-900 border border-slate-800 p-4 flex flex-col gap-2">
                            <div className="flex items-start justify-between gap-2">
                              <span className="font-semibold text-sm text-white">{cs.name}</span>
                              <StatusBadge status={cs.status} />
                            </div>
                            <p className="text-[11px] text-slate-400 line-clamp-2">{cs.source_summary || cs.description || 'No study materials uploaded yet.'}</p>
                            <div className="flex items-center gap-3 pt-1">
                              <button
                                type="button"
                                onClick={() => { setTab('other'); loadCustomDetail(cs.id); }}
                                className="text-xs text-brand-lavender hover:text-white font-medium"
                              >
                                Manage / Upload Files
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDeleteCustomSubject(cs.id)}
                                className="text-xs text-rose-400 hover:text-rose-300 ml-auto"
                              >
                                Remove
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          ) : (
            <form onSubmit={handleCreateOrUpdateCustom} className="space-y-4">
              {activeCustom && (
                <div className="rounded-xl bg-navy-900 border border-slate-800 p-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-xs text-slate-400">Knowledge Preparation Status</p>
                    <div className="mt-1 flex items-center gap-2">
                      <StatusBadge status={processing ? 'Processing' : activeCustom.status} />
                      <span className="text-xs text-slate-300">{activeCustom.source_summary}</span>
                    </div>
                    {activeCustom.status_message && (
                      <p className="text-xs text-slate-400 mt-1.5">{activeCustom.status_message}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    disabled={processing}
                    onClick={async () => {
                      setProcessing(true);
                      try {
                        const r = await api.reprocessCustomSubject(activeCustom.id);
                        setInfoMsg(r.processing?.status_message || 'Re-indexed.');
                        await loadCustomDetail(activeCustom.id);
                        onUpdated?.();
                      } catch (err) {
                        setError(err.message);
                      } finally {
                        setProcessing(false);
                      }
                    }}
                    className="sl-btn-secondary text-xs py-1.5"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${processing ? 'animate-spin' : ''}`} />
                    Rebuild KB
                  </button>
                </div>
              )}

              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="sl-label">1. Subject Name *</label>
                  <input
                    className="sl-input"
                    required
                    value={customForm.name}
                    onChange={(e) => setCustomForm({ ...customForm, name: e.target.value })}
                    placeholder="e.g., Quantum Computing, Compiler Design"
                  />
                </div>
                <div>
                  <label className="sl-label">4. Current Knowledge Level</label>
                  <select
                    className="sl-input"
                    value={customForm.knowledge_level}
                    onChange={(e) => setCustomForm({ ...customForm, knowledge_level: e.target.value })}
                  >
                    <option>Beginner</option>
                    <option>Intermediate</option>
                    <option>Advanced</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="sl-label">2. Subject Description & Verified Notes</label>
                <textarea
                  rows={3}
                  className="sl-input"
                  value={customForm.description}
                  onChange={(e) => setCustomForm({ ...customForm, description: e.target.value })}
                  placeholder="Provide a summary, key definitions, or syllabus notes. Longer notes or uploaded files help SmartLearn AI ground questions accurately without fabrication."
                />
              </div>

              <div>
                <label className="sl-label">3. Topics and Subtopics (one per line or comma-separated)</label>
                <textarea
                  rows={3}
                  className="sl-input"
                  value={customForm.topics}
                  onChange={(e) => setCustomForm({ ...customForm, topics: e.target.value })}
                  placeholder={"Qubits and Superposition\nQuantum Gates\nEntanglement"}
                />
              </div>

              {/* 5. Document Upload */}
              <div className="space-y-2">
                <label className="sl-label">5. Upload Study Materials (PDF, DOC, DOCX, PPT, PPTX — multiple allowed)</label>
                <label className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-700 hover:border-brand-purple/60 bg-navy-900/70 px-4 py-6 cursor-pointer transition">
                  <Upload className="w-5 h-5 text-brand-lavender mb-1.5" />
                  <span className="text-xs font-medium text-slate-200">Click to select study documents</span>
                  <span className="text-[11px] text-slate-500 mt-0.5">Supports multiple PDF, DOC, DOCX, PPT, PPTX files</span>
                  <input
                    type="file"
                    multiple
                    accept=".pdf,.doc,.docx,.ppt,.pptx"
                    className="hidden"
                    onChange={(e) => {
                      const files = Array.from(e.target.files || []);
                      if (!files.length) return;
                      if (activeCustom?.id) {
                        handleUploadMore(files);
                      } else {
                        setSelectedFiles((prev) => [...prev, ...files]);
                      }
                      e.target.value = '';
                    }}
                  />
                </label>

                {/* Pending files before creation */}
                {selectedFiles.length > 0 && (
                  <ul className="space-y-1.5 pt-1">
                    {selectedFiles.map((f, idx) => (
                      <li key={idx} className="flex items-center justify-between rounded-lg bg-navy-900 border border-slate-800 px-3 py-2 text-xs">
                        <span className="inline-flex items-center gap-2 text-slate-200 truncate">
                          <FileText className="w-3.5 h-3.5 text-brand-sky shrink-0" />
                          <span className="truncate">{f.name}</span>
                          <span className="text-slate-500">({Math.max(1, Math.round(f.size / 1024))} KB)</span>
                        </span>
                        <button
                          type="button"
                          onClick={() => setSelectedFiles((prev) => prev.filter((_, i) => i !== idx))}
                          className="text-slate-400 hover:text-rose-400 p-1"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}

                {/* Already uploaded files */}
                {activeDocs.length > 0 && (
                  <div className="space-y-2 pt-2">
                    <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">Uploaded Files</p>
                    <input
                      ref={replaceInputRef}
                      type="file"
                      accept=".pdf,.doc,.docx,.ppt,.pptx"
                      className="hidden"
                      onChange={(e) => {
                        if (e.target.files?.length && replaceTargetDocId) {
                          handleUploadMore(Array.from(e.target.files), replaceTargetDocId);
                        }
                        e.target.value = '';
                      }}
                    />
                    {activeDocs.map((doc) => (
                      <div key={doc.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-navy-900 border border-slate-800 px-3 py-2.5 text-xs">
                        <div className="min-w-0 flex-1">
                          <p className="text-slate-100 font-medium flex items-center gap-1.5 truncate">
                            <FileText className="w-3.5 h-3.5 text-brand-lavender shrink-0" />
                            <span className="truncate">{doc.original_filename}</span>
                          </p>
                          <p className="text-[11px] text-slate-500 mt-0.5">
                            {Math.max(1, Math.round(doc.file_size / 1024))} KB · {doc.chunk_count} chunk(s) ·{' '}
                            <span className={doc.extraction_status === 'extracted' ? 'text-emerald-400' : 'text-amber-400'}>
                              {doc.extraction_status}
                            </span>
                            {doc.error_message ? ` — ${doc.error_message}` : ''}
                          </p>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => {
                              setReplaceTargetDocId(doc.id);
                              replaceInputRef.current?.click();
                            }}
                            className="text-[11px] px-2.5 py-1 rounded-lg bg-navy-800 border border-slate-700 text-slate-300 hover:text-white"
                          >
                            Replace
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRemoveDoc(doc.id)}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10"
                            title="Remove file"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="pt-2 flex items-center justify-end gap-3">
                <button type="button" onClick={onClose} className="sl-btn-secondary">
                  Close
                </button>
                <button type="submit" disabled={processing} className="sl-btn-primary">
                  {processing && <Loader2 className="w-4 h-4 animate-spin" />}
                  {activeCustom ? 'Save Changes & Rebuild Knowledge Base' : 'Save Subject & Process Materials'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
