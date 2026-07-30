import { Link } from 'react-router-dom'
import Card from '../components/ui/Card'
import Button from '../components/ui/Button'

export default function Landing() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-6">
      <div className="w-full max-w-2xl text-center">
        <h1 className="text-4xl font-bold text-white sm:text-5xl">
          RIT <span className="text-brand-400">Connectors</span>
        </h1>
        <p className="mt-4 text-slate-400">Real-time, team-based quizzes for college events.</p>

        <div className="mt-10 grid gap-4 sm:grid-cols-2">
          <Card className="flex flex-col items-center gap-3 py-8">
            <p className="text-sm text-slate-400">Hosting an event?</p>
            <Button as={Link} to="/admin/login" className="w-full">
              Admin login
            </Button>
          </Card>
          <Card className="flex flex-col items-center gap-3 py-8">
            <p className="text-sm text-slate-400">Joining a quiz?</p>
            <Button as={Link} to="/join" variant="secondary" className="w-full">
              Join with code
            </Button>
          </Card>
        </div>
      </div>
    </div>
  )
}
