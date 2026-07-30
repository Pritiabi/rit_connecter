import { Link } from 'react-router-dom'
import Button from '../../components/ui/Button'

export default function QuizCompletedState({ quizTitle, teamName, sessionId }) {
  return (
    <div className="animate-slide-up text-center">
      <h1 className="text-xl font-bold text-white">Quiz completed!</h1>
      <p className="mt-1 text-sm text-slate-400">
        {teamName}, thanks for playing {quizTitle}.
      </p>
      {sessionId && (
        <Button as={Link} to={`/student/session/${sessionId}/leaderboard`} className="mt-6">
          View leaderboard
        </Button>
      )}
    </div>
  )
}
