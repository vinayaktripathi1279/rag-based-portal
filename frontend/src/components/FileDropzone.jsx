import { useRef, useState } from 'react';
import { FileUp, UploadCloud } from 'lucide-react';

const ALLOWED_EXT = ['.pdf', '.docx', '.txt'];
const MAX_SIZE_BYTES = 20 * 1024 * 1024;

export default function FileDropzone({ onFileSelected, uploading, progress }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState('');

  const validateAndEmit = (file) => {
    setLocalError('');
    if (!file) return;
    const lowerName = file.name.toLowerCase();
    const validExt = ALLOWED_EXT.some((ext) => lowerName.endsWith(ext));
    if (!validExt) {
      setLocalError('Unsupported file format. Please upload a PDF, DOCX, or TXT file.');
      return;
    }
    if (file.size === 0) {
      setLocalError('The selected file is empty.');
      return;
    }
    if (file.size > MAX_SIZE_BYTES) {
      setLocalError('File exceeds the 20 MB upload limit.');
      return;
    }
    onFileSelected(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    if (uploading) return;
    const file = e.dataTransfer.files?.[0];
    validateAndEmit(file);
  };

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!uploading) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        onClick={() => !uploading && inputRef.current?.click()}
        className={`relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-all cursor-pointer ${
          dragging
            ? 'border-brand-500 bg-brand-50/70'
            : 'border-slate-200 bg-white hover:border-brand-300 hover:bg-slate-50/60'
        } ${uploading ? 'pointer-events-none opacity-85' : ''}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,.txt"
          className="hidden"
          onChange={(e) => {
            validateAndEmit(e.target.files?.[0]);
            e.target.value = '';
          }}
        />
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-brand-600 mb-3">
          {uploading ? <FileUp className="h-6 w-6 animate-bounce" /> : <UploadCloud className="h-6 w-6" />}
        </div>
        <p className="text-sm font-semibold text-slate-900">
          {uploading ? 'Uploading and indexing document...' : 'Drop your document here, or click to browse'}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Supports PDF, DOCX, and TXT up to 20 MB • Automatically chunked & embedded
        </p>

        {uploading && (
          <div className="mt-5 w-full max-w-xs">
            <div className="flex justify-between text-[11px] font-medium text-slate-500 mb-1">
              <span>{progress < 100 ? 'Uploading...' : 'Generating embeddings...'}</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-brand-600 transition-all duration-300"
                style={{ width: `${Math.max(8, progress)}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {localError && (
        <p className="mt-2.5 text-xs font-medium text-rose-600">{localError}</p>
      )}
    </div>
  );
}
