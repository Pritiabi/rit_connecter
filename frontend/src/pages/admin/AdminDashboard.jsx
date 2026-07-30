import { Link } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Button from '../../components/ui/Button'
import EventList from './EventList'

export default function AdminDashboard() {
  return (
    <div>
      <PageHeader
        eyebrow="Admin"
        title="Events"
        description="Create and manage college event quizzes."
        actions={
          <Button as={Link} to="/admin/events/new">
            + Create Event
          </Button>
        }
      />
      <EventList />
    </div>
  )
}
