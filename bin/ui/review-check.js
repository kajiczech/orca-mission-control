// The POST only requests a scan. Subsequent snapshots carry the dispatcher's result.
export function reviewCheck(fetch) {
  const button = document.getElementById('check-reviews')
  const status = document.getElementById('check-status')
  let sending = false
  let snapshot = {}
  let error = ''

  function render(data) {
    const { state, at, empty } = data.review_check || {}
    if (state !== snapshot.review_check?.state || at !== snapshot.review_check?.at) error = ''
    snapshot = data
    const blocked = data.syncing ? 'Waiting for the board to refresh.' :
      data.dry ? 'Checks are disabled in preview.' :
      state === 'unavailable' ? 'Cannot read the reviews board.' : ''
    const pending = state === 'pending'
    button.disabled = sending || pending || !!blocked
    button.textContent = sending ? 'Requesting…' : pending ? 'Checking…' : 'Check for updates'
    const messages = {
      pending: 'Waiting for the dispatcher to report back.',
      partial: 'Some sources could not be checked. Try again.',
      complete: empty ? 'No new requests.' : 'Check complete. The board refreshes automatically.',
      unconfirmed: 'No result confirmed after 5 minutes. You can retry.'
    }
    const last = at ? 'Last scan · ' + at : ''
    const details = [messages[state], last].filter(Boolean).join(' ')
    status.textContent = blocked || (sending ? '' : error || details)
  }

  button.addEventListener('click', async () => {
    if (button.disabled || sending) return
    sending = true
    error = ''
    render(snapshot)
    try {
      const response = await fetch('/check-reviews', {method: 'POST', headers: {'X-Mission-Control': 'check-reviews'}})
      if (response.ok) snapshot = {...snapshot, review_check: {state: 'pending'}}
      else error = response.headers.get('content-type')?.includes('text/html')
        ? 'Check failed. Refresh and retry.' : await response.text()
    } catch {
      error = 'Could not confirm the request. Check the connection.'
    } finally {
      sending = false
      render(snapshot)
    }
  })
  return render
}
