import { Outlet } from 'react-router-dom'

export default function StudentLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-slate-950">
      <header className="border-b border-slate-800 px-6 py-4 text-center">
        <span className="text-lg font-bold text-white">
          RIT <span className="text-brand-400">Connectors</span>
        </span>
      </header>
      <main className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center px-6 py-10">
        <Outlet />
      </main>
    </div>
  )
}
