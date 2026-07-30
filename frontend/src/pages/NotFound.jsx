import { Link } from 'react-router-dom'
import Button from '../components/ui/Button'

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-slate-950 px-6 text-center">
      <p className="text-6xl font-bold text-slate-700">404</p>
      <p className="text-slate-400">This page doesn't exist.</p>
      <Button as={Link} to="/" variant="secondary">
        Go home
      </Button>
    </div>
  )
}
