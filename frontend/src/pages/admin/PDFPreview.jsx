import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { REPORT_KINDS, downloadBlob, fetchExportBlob } from '../../services/reportsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function PDFPreview() {
  const { eventId, report } = useParams()
  const [blob, setBlob] = useState(null)
  const [blobUrl, setBlobUrl] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    let url = null
    fetchExportBlob(eventId, 'pdf', report)
      .then((data) => {
        if (cancelled) return
        setBlob(data)
        url = URL.createObjectURL(data)
        setBlobUrl(url)
      })
      .catch((err) => !cancelled && setError(getErrorMessage(err, 'Could not generate this PDF.')))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [eventId, report])

  const label = REPORT_KINDS.find((k) => k.value === report)?.label ?? report

  return (
    <div>
      <PageHeader
        eyebrow="PDF Preview"
        title={label}
        actions={
          <>
            <Button disabled={!blob} onClick={() => downloadBlob(blob, `${report}-export.pdf`)} className="!px-4 !py-2 text-xs">
              Download
            </Button>
            <Button as={Link} to={`/admin/events/${eventId}/export`} variant="secondary" className="!px-4 !py-2 text-xs">
              ← Back to export
            </Button>
          </>
        }
      />

      {loading && <LoadingSpinner label="Generating PDF…" />}
      {error && <Card className="border-red-900 text-center text-red-300">{error}</Card>}
      {blobUrl && (
        <div className="overflow-hidden rounded-2xl border border-slate-800" style={{ height: '80vh' }}>
          <iframe title="PDF preview" src={blobUrl} className="h-full w-full" />
        </div>
      )}
    </div>
  )
}
