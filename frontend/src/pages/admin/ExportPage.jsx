import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import { REPORT_KINDS, downloadBlob, fetchExportBlob } from '../../services/reportsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function ExportPage() {
  const { eventId } = useParams()
  const [busyKey, setBusyKey] = useState(null)
  const [error, setError] = useState('')

  async function handleDownload(report, format) {
    const key = `${report}-${format}`
    setBusyKey(key)
    setError('')
    try {
      const blob = await fetchExportBlob(eventId, format, report)
      downloadBlob(blob, `${report}-export.${format}`)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not generate this export.'))
    } finally {
      setBusyKey(null)
    }
  }

  return (
    <div>
      <PageHeader
        eyebrow="Export"
        title="Export reports"
        description="Generated on demand — nothing is stored on the server."
        actions={
          <Button as={Link} to={`/admin/events/${eventId}/analytics`} variant="secondary" className="!px-4 !py-2 text-xs">
            ← Back to analytics
          </Button>
        }
      />

      {error && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</p>
      )}

      <div className="space-y-3">
        {REPORT_KINDS.map((kind) => (
          <Card key={kind.value} className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <h3 className="font-semibold text-white">{kind.label}</h3>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                disabled={busyKey === `${kind.value}-csv`}
                onClick={() => handleDownload(kind.value, 'csv')}
                className="!px-3 !py-2 text-xs"
              >
                {busyKey === `${kind.value}-csv` ? 'Preparing…' : 'Download CSV'}
              </Button>
              <Button
                variant="secondary"
                disabled={busyKey === `${kind.value}-pdf`}
                onClick={() => handleDownload(kind.value, 'pdf')}
                className="!px-3 !py-2 text-xs"
              >
                {busyKey === `${kind.value}-pdf` ? 'Preparing…' : 'Download PDF'}
              </Button>
              <Button as={Link} to={`/admin/events/${eventId}/export/preview/${kind.value}`} className="!px-3 !py-2 text-xs">
                Preview PDF
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}
