import { useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { Mic, Upload, FileAudio2, CircleStop, Loader2 } from 'lucide-react'
import client, { getErrorMessage } from '../lib/api'

interface VoiceAnnotation {
  annotation_id: number
  drawing_id: number
  annotation_type: string
  voice_file_url: string | null
  voice_transcript: string | null
  transcript_status: string
  x_position: number
  y_position: number
  color: string
  created_at: string | null
}

interface Props {
  drawingId: number
  defaultX?: number
  defaultY?: number
}

/**
 * Voice-annotation capture for a drawing — Phase A from the audit-pipeline
 * recipe, adapted for DrawMark's drawing entity.
 *
 * Architects record verbally on-site ("Egress corridor on Level 3 is 36
 * inches — needs 44 inches per ADA") and the transcript becomes an
 * Annotation row tagged annotation_type=`voice`. The transcript is also
 * what feeds the future IBC/ADA compliance cross-reference.
 */
export default function VoiceAnnotation({ drawingId, defaultX = 0, defaultY = 0 }: Props) {
  const [items, setItems] = useState<VoiceAnnotation[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isUploading, setIsUploading] = useState(false)
  const [isRecording, setIsRecording] = useState(false)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])

  useEffect(() => {
    let cancelled = false
    const load = async () => {
      try {
        const res = await client.get<VoiceAnnotation[]>(
          `/voice-annotations/drawing/${drawingId}`,
        )
        if (!cancelled) setItems(res.data)
      } catch (err) {
        if (import.meta.env.DEV) console.warn('Failed to load voice annotations', err)
        toast.error('Could not load voice annotations')
      } finally {
        if (!cancelled) setIsLoading(false)
      }
    }
    if (drawingId) load()
    return () => {
      cancelled = true
    }
  }, [drawingId])

  async function uploadBlob(blob: Blob, filename: string) {
    setIsUploading(true)
    try {
      const file = new File([blob], filename, { type: blob.type || 'audio/webm' })
      const fd = new FormData()
      fd.append('file', file)
      fd.append('x_position', String(defaultX))
      fd.append('y_position', String(defaultY))
      fd.append('color', '#FF5722')
      const res = await client.post<VoiceAnnotation>(
        `/voice-annotations/drawing/${drawingId}/upload`,
        fd,
        { headers: { 'Content-Type': 'multipart/form-data' } },
      )
      setItems((prev) => [res.data, ...prev])
      toast.success('Voice annotation transcribed')
    } catch (err: unknown) {
      if (import.meta.env.DEV) console.warn('Voice annotation upload failed', err)
      toast.error(getErrorMessage(err, 'Voice annotation upload failed'))
    } finally {
      setIsUploading(false)
    }
  }

  async function startRecording() {
    if (isRecording) return
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      chunksRef.current = []
      const recorder = new MediaRecorder(stream)
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' })
        const ext = (recorder.mimeType || 'audio/webm').includes('mp4') ? 'm4a' : 'webm'
        stream.getTracks().forEach((t) => t.stop())
        uploadBlob(blob, `annotation-${Date.now()}.${ext}`)
      }
      recorder.start()
      mediaRecorderRef.current = recorder
      setIsRecording(true)
    } catch (err) {
      if (import.meta.env.DEV) console.warn('Microphone permission error', err)
      toast.error('Microphone permission denied or unavailable')
    }
  }

  function stopRecording() {
    if (!isRecording) return
    mediaRecorderRef.current?.stop()
    setIsRecording(false)
  }

  function onFilePicked(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    uploadBlob(file, file.name)
    e.target.value = ''
  }

  return (
    <div className="bg-white rounded-xl shadow-card border border-paper-200 p-4">
      <div className="flex justify-between items-start mb-3">
        <div>
          <h2 className="text-lg font-display font-bold text-ink-900 flex items-center gap-2">
            <FileAudio2 size={18} className="text-brand-600" />
            Voice annotations
          </h2>
          <p className="text-xs text-ink-600 mt-1">
            Whisper Large v3 transcribes spoken comments during site walks. The transcript
            becomes the annotation body and the input for code-compliance cross-reference.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="bg-paper-100 hover:bg-paper-200 text-ink-800 text-sm font-medium py-2 px-3 rounded-md flex items-center gap-2 cursor-pointer">
            <Upload size={14} />
            <span>Upload audio</span>
            <input
              type="file"
              accept="audio/*"
              className="hidden"
              onChange={onFilePicked}
              disabled={isUploading || isRecording}
            />
          </label>
          {isRecording ? (
            <button
              onClick={stopRecording}
              className="bg-red-600 hover:bg-red-700 text-white font-medium py-2 px-3 rounded-md flex items-center gap-2"
            >
              <CircleStop size={14} />
              Stop recording
            </button>
          ) : (
            <button
              onClick={startRecording}
              disabled={isUploading}
              className="bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white font-medium py-2 px-3 rounded-md flex items-center gap-2"
            >
              <Mic size={14} />
              Record annotation
            </button>
          )}
        </div>
      </div>

      {isUploading && (
        <div className="mb-3 flex items-center gap-2 text-sm text-brand-700 bg-brand-50 border border-brand-100 rounded-lg p-3">
          <Loader2 className="animate-spin" size={16} />
          Transcribing…
        </div>
      )}

      {isLoading ? (
        <div className="text-sm text-ink-600 py-4">Loading voice annotations…</div>
      ) : items.length === 0 ? (
        <div className="text-center py-6 text-ink-600">
          <FileAudio2 size={32} className="mx-auto mb-2 text-brand-100" />
          <p className="font-medium text-ink-700">No voice annotations yet</p>
          <p className="text-sm mt-1">
            Record an on-site comment or upload a voice memo to attach it to this drawing.
          </p>
        </div>
      ) : (
        <ul className="space-y-3">
          {items.map((a) => (
            <li key={a.annotation_id} className="border border-paper-200 rounded-lg p-3">
              <div className="flex items-center justify-between mb-2 text-xs text-ink-600">
                <span>
                  {a.created_at ? new Date(a.created_at).toLocaleString() : 'pending'} ·{' '}
                  {a.transcript_status}
                </span>
                <span className="font-mono text-[11px]">
                  ({a.x_position.toFixed(0)}, {a.y_position.toFixed(0)})
                </span>
              </div>
              <p className="text-sm text-ink-800 whitespace-pre-wrap">
                {a.voice_transcript || a.voice_file_url || 'No transcript text.'}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
