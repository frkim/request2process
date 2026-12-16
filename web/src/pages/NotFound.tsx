import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'
import { Button, EmptyState } from '../components/ui'

export default function NotFound() {
  return (
    <div className="panel">
      <EmptyState icon={<Compass className="size-5" />} title="Page not found" detail="This view does not exist in the control tower." action={<Link to="/"><Button size="sm">Back to overview</Button></Link>} />
    </div>
  )
}
