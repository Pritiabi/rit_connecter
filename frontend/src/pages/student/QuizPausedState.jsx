export default function QuizPausedState() {
  return (
    <div className="animate-slide-up rounded-2xl border border-amber-900 bg-amber-950/30 p-8 text-center">
      <p className="text-lg font-semibold text-amber-300">Quiz paused</p>
      <p className="mt-1 text-sm text-amber-200/80">The admin has paused the quiz. Hang tight — it'll resume shortly.</p>
    </div>
  )
}
