import { useRef, useState, type FormEvent } from 'react'
import { toast } from 'sonner'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { UserRoundCheck } from 'lucide-react'
import { api, label } from '../api/client'
import type { Review } from '../types'

export function ReviewForm({ id, reviewer }: { id: string; reviewer: string }) {
  const [draft, set] = useState<Omit<Review, 'reviewer'>>({ decision: '', notes: '' })
  const [error, show] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)
  const client = useQueryClient()
  const mutation = useMutation({
    mutationFn: () => api.post('/cases/' + id + '/review', draft),
    onSuccess: () => toast.success('Decision recorded'),
    onError: (e) => toast.error(e.message),
    onSettled: () => {
      dialog.current?.close()
      client.invalidateQueries()
    },
  })
  function check(event: FormEvent) {
    event.preventDefault()
    if (!draft.decision || draft.notes.trim().length < 3) {
      show('Select a decision and enter review notes.')
      return
    }
    show('')
    dialog.current?.showModal()
  }
  return (
    <section className="panel">
      <h2>
        <UserRoundCheck />
        Reviewer decision
      </h2>
      <form onSubmit={check} noValidate className="stack">
        <label>
          Reviewer
          <input value={reviewer} readOnly />
        </label>
        <label>
          Decision
          <select
            required
            value={draft.decision}
            onChange={(e) => set({ ...draft, decision: e.target.value })}
          >
            <option value="">Choose a decision</option>
            <option value="CONFIRMED_FRAUD">Confirm fraud</option>
            <option value="CONFIRMED_LEGITIMATE">Confirm legitimate</option>
            <option value="ESCALATED">Escalate</option>
          </select>
        </label>
        <label>
          Review notes
          <textarea
            rows={4}
            required
            placeholder="Explain your decision"
            maxLength={1500}
            value={draft.notes}
            onChange={(e) => set({ ...draft, notes: e.target.value })}
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button className="primary">Submit review</button>
      </form>
      <dialog ref={dialog} aria-label="Confirm review">
        <h2>Submit this decision?</h2>
        <p>
          {id} · {reviewer} · {label(draft.decision)}
        </p>
        <p className="wrap-anywhere">{draft.notes}</p>
        <div className="flex gap-3 justify-end">
          <button disabled={mutation.isPending} onClick={() => dialog.current?.close()}>
            Cancel
          </button>
          <button
            className="primary"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate()}
          >
            Confirm decision
          </button>
        </div>
      </dialog>
    </section>
  )
}
