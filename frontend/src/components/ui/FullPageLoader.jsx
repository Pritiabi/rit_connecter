import LoadingSpinner from './LoadingSpinner'

export default function FullPageLoader({ label = 'Loading…' }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950">
      <LoadingSpinner label={label} />
    </div>
  )
}
