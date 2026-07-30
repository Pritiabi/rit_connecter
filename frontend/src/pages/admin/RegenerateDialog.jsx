import Button from '../../components/ui/Button'

/** Confirmation modal shared by "regenerate this question" and "regenerate
 * entire quiz" — `scope` picks the message. Only rendered by the parent
 * while open, so there's no internal open/closed state. */
export default function RegenerateDialog({ scope, questionPreview, onConfirm, onCancel, loading }) {
  const isAll = scope === 'all'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
      <div className="w-full max-w-md animate-slide-up rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
        <h2 className="text-lg font-bold text-white">
          {isAll ? 'Regenerate the entire quiz?' : 'Regenerate this question?'}
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          {isAll
            ? 'This replaces every draft question currently in review with a brand-new batch from Gemini. Any edits you\'ve made so far will be lost.'
            : `Gemini will write a new version to replace: "${questionPreview}". This won't affect any other question.`}
        </p>
        <div className="mt-6 flex justify-end gap-3">
          <Button variant="secondary" onClick={onCancel} disabled={loading}>
            Cancel
          </Button>
          <Button onClick={onConfirm} disabled={loading}>
            {loading ? 'Regenerating…' : 'Regenerate'}
          </Button>
        </div>
      </div>
    </div>
  )
}
