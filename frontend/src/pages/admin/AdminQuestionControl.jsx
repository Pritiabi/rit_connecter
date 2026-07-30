import Button from '../../components/ui/Button'
import LiveQuestionPreview from './LiveQuestionPreview'

export default function AdminQuestionControl({ session, summary, onOpenNext, onReopen, onClose, onReveal, onSkip, busy }) {
  const question = session.current_question
  const stateStatus = question?.state_status
  const isLastQuestion = session.current_question_index >= session.total_questions - 1

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between text-sm text-slate-400">
        <span>
          Question {Math.max(session.current_question_index + 1, 0)} of {session.total_questions}
        </span>
        <span>{session.team_count} team(s) in this event</span>
      </div>

      <LiveQuestionPreview question={question} serverTime={session.server_time} summary={summary} />

      <div className="flex flex-wrap gap-3">
        {!isLastQuestion && stateStatus !== 'open' && (
          <Button onClick={onOpenNext} disabled={busy}>
            {question ? 'Open next question' : 'Open first question'}
          </Button>
        )}
        {stateStatus === 'open' && (
          <Button onClick={onClose} disabled={busy}>
            Close question
          </Button>
        )}
        {stateStatus === 'closed' && (
          <>
            <Button onClick={onReveal} disabled={busy}>
              Reveal correct answer
            </Button>
            <Button variant="secondary" onClick={onReopen} disabled={busy}>
              Reopen question
            </Button>
          </>
        )}
        {question && stateStatus !== 'revealed' && (
          <Button variant="secondary" onClick={onSkip} disabled={busy}>
            Skip question
          </Button>
        )}
      </div>
    </div>
  )
}
