export default function QuizWaitingState({ message = 'Waiting for the next question…' }) {
  return (
    <div className="animate-slide-up text-center">
      <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center">
        <span className="relative flex h-4 w-4">
          <span className="absolute inline-flex h-full w-full animate-pulse-ring rounded-full bg-brand-400" />
          <span className="relative inline-flex h-4 w-4 rounded-full bg-brand-500" />
        </span>
      </div>
      <p className="text-lg text-slate-300">{message}</p>
    </div>
  )
}
