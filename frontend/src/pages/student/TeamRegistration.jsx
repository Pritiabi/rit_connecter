import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { getEventByCode } from '../../services/eventsApi'
import { registerTeam } from '../../services/teamsApi'
import { saveTeamToken } from '../../services/teamSession'
import { getErrorMessage } from '../../services/apiClient'

const MEMBER_FIELDS = ['member_2', 'member_3', 'member_4']

export default function TeamRegistration() {
  const { joinCode } = useParams()
  const navigate = useNavigate()

  const [event, setEvent] = useState(null)
  const [loadError, setLoadError] = useState('')

  const [form, setForm] = useState({
    team_name: '',
    leader_name: '',
    member_2: '',
    member_3: '',
    member_4: '',
    department: '',
    year: '',
    college_name: '',
  })
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    getEventByCode(joinCode)
      .then((data) => !cancelled && setEvent(data))
      .catch((err) => !cancelled && setLoadError(getErrorMessage(err, 'This event could not be found.')))
    return () => {
      cancelled = true
    }
  }, [joinCode])

  function handleChange(e) {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const payload = { ...form }
      MEMBER_FIELDS.forEach((field) => {
        if (!payload[field]) delete payload[field]
      })
      if (!payload.college_name) delete payload.college_name

      const result = await registerTeam(joinCode, payload)
      saveTeamToken(result.team_token)
      navigate(`/play/${joinCode}/lobby`)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not register your team.'))
    } finally {
      setSubmitting(false)
    }
  }

  if (loadError) {
    return (
      <Card className="border-red-900 text-center text-red-300">{loadError}</Card>
    )
  }

  if (!event) {
    return <LoadingSpinner label="Loading event…" />
  }

  const maxMembers = event.max_team_size ?? 4
  const visibleMemberFields = MEMBER_FIELDS.slice(0, Math.max(maxMembers - 1, 0))

  return (
    <Card className="animate-slide-up">
      <h1 className="text-xl font-bold text-white">Team registration</h1>
      <p className="mt-1 text-sm text-slate-400">
        {event.name} · Code: <span className="font-mono">{joinCode}</span>
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <div>
          <label htmlFor="team-name" className="mb-1.5 block text-xs font-medium text-slate-400">Team name</label>
          <input
            id="team-name"
            name="team_name"
            required
            minLength={2}
            className="input-field"
            value={form.team_name}
            onChange={handleChange}
          />
        </div>

        <div>
          <label htmlFor="leader-name" className="mb-1.5 block text-xs font-medium text-slate-400">Team leader name</label>
          <input
            id="leader-name"
            name="leader_name"
            required
            minLength={2}
            className="input-field"
            value={form.leader_name}
            onChange={handleChange}
          />
        </div>

        {visibleMemberFields.map((field, index) => (
          <div key={field}>
            <label htmlFor={field} className="mb-1.5 block text-xs font-medium text-slate-400">
              Member {index + 2} <span className="text-slate-500">(optional)</span>
            </label>
            <input id={field} name={field} className="input-field" value={form[field]} onChange={handleChange} />
          </div>
        ))}

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label htmlFor="team-department" className="mb-1.5 block text-xs font-medium text-slate-400">Department</label>
            <input
              id="team-department"
              name="department"
              required
              className="input-field"
              value={form.department}
              onChange={handleChange}
            />
          </div>
          <div>
            <label htmlFor="team-year" className="mb-1.5 block text-xs font-medium text-slate-400">Year</label>
            <input id="team-year" name="year" required className="input-field" value={form.year} onChange={handleChange} />
          </div>
        </div>

        <div>
          <label htmlFor="team-college-name" className="mb-1.5 block text-xs font-medium text-slate-400">
            College name <span className="text-slate-500">(optional)</span>
          </label>
          <input
            id="team-college-name"
            name="college_name"
            className="input-field"
            value={form.college_name}
            onChange={handleChange}
          />
        </div>

        {error && (
          <p className="rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-300">
            {error}
          </p>
        )}

        <Button type="submit" disabled={submitting} className="w-full">
          {submitting ? 'Registering…' : 'Register team'}
        </Button>
      </form>
    </Card>
  )
}
