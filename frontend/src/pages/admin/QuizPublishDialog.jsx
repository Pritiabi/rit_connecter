import Button from '../../components/ui/Button'

/** Confirmation modal shown before publishing or unpublishing a quiz — only
 * rendered by the parent while open, so there's no internal open/closed state. */
export default function QuizPublishDialog({ quiz, mode, onConfirm, onCancel, loading }) {
  const isPublish = mode === 'publish'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
      <div className="w-full max-w-md animate-slide-up rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
        <h2 className="text-lg font-bold text-white">
          {isPublish ? 'Publish this quiz?' : 'Unpublish this quiz?'}
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          {isPublish
            ? `"${quiz.title}" has ${quiz.question_count} question${quiz.question_count === 1 ? '' : 's'}. Once published, you won't be able to edit, add, or reorder questions until you unpublish it again.`
            : `"${quiz.title}" will go back to Draft. You'll be able to edit its questions again, but it won't be usable to run a live round until you republish.`}
        </p>
        <div className="mt-6 flex justify-end gap-3">
          <Button variant="secondary" onClick={onCancel} disabled={loading}>
            Cancel
          </Button>
          <Button onClick={onConfirm} disabled={loading}>
            {loading ? 'Working…' : isPublish ? 'Publish' : 'Unpublish'}
          </Button>
        </div>
      </div>
    </div>
  )
}
