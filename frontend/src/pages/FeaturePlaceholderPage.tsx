
import { ArrowLeft, Construction, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

interface FeaturePlaceholderPageProps {
  title: string
  description: string
}

export default function FeaturePlaceholderPage({
  title,
  description,
}: FeaturePlaceholderPageProps) {
  const navigate = useNavigate()

  return (
    <>
      <div className="eyebrow">
        <Sparkles size={13} className="eyebrow-icon" />
        <span>AURA WORKSPACE</span>
      </div>

      <div className="page-heading">
        <div>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
      </div>

      <section className="panel">
        <div className="activity-empty">
          <div className="activity-empty-icon">
            <Construction size={20} />
          </div>

          <strong>This module is being implemented</strong>

          <p>
            This area has its own route and shared workspace context.
            Its complete functionality will be added in the next
            development milestones.
          </p>

          <button
            type="button"
            className="primary-button mt-4"
            onClick={() => navigate('/')}
          >
            <ArrowLeft size={15} />
            Back to overview
          </button>
        </div>
      </section>
    </>
  )
}
