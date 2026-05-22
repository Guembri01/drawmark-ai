import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'
import { Button } from '../components/ui'

export default function NotFoundPage() {
  return (
    <div className="min-h-screen bg-paper-50 flex items-center justify-center p-6">
      <div className="max-w-md w-full text-center">
        <div className="mx-auto w-14 h-14 rounded-xl bg-ai-gradient flex items-center justify-center text-white shadow-ai mb-4">
          <Compass size={24} />
        </div>
        <div className="text-7xl font-display font-bold bg-ai-gradient bg-clip-text text-transparent num-tabular">
          404
        </div>
        <h1 className="font-display text-2xl font-bold text-ink-900 mt-2">Page not found</h1>
        <p className="text-ink-600 mt-2">
          We couldn't find that page. It may have been moved or never existed.
        </p>
        <Link to="/" className="inline-block mt-6">
          <Button variant="primary">Back to dashboard</Button>
        </Link>
      </div>
    </div>
  )
}
