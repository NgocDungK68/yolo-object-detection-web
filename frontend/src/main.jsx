import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

const api = (import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : '')).replace(/\/$/, '')
const format = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 })

function Media({ url, video, label }) {
  return video
    ? <video src={url} controls playsInline aria-label={label} />
    : <img src={url} alt={label} />
}

function App() {
  const [config, setConfig] = useState(null)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState('')
  const [confidence, setConfidence] = useState(0.25)
  const [result, setResult] = useState(null)
  const [resultUrl, setResultUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const video = /\.mp4$/i.test(file?.name ?? '')

  useEffect(() => {
    fetch(api + '/api/config')
      .then(response => {
        if (!response.ok) throw new Error()
        return response.json()
      })
      .then(settings => {
        setConfig(settings)
        setConfidence(settings.default_confidence)
      })
      .catch(() => setError('Không kết nối được API. Hãy tải lại trang khi backend sẵn sàng.'))
  }, [])

  useEffect(() => {
    if (!file) return
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  useEffect(() => {
    if (!resultUrl) return
    return () => URL.revokeObjectURL(resultUrl)
  }, [resultUrl])

  function selectFile(event) {
    setError('')
    setPreview('')
    setResult(null)
    setResultUrl('')
    const selected = event.target.files[0]
    if (selected && !/\.(jpe?g|png|mp4)$/i.test(selected.name)) {
      setError('Chỉ hỗ trợ JPG, JPEG, PNG và MP4.')
      setFile(null)
      return
    }
    if (selected && selected.size > config.max_upload_mb * 1024 * 1024) {
      setError(`File tối đa ${config.max_upload_mb} MiB.`)
      setFile(null)
      return
    }
    setFile(selected ?? null)
  }

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setResult(null)
    setResultUrl('')
    const form = new FormData()
    form.append('file', file)
    form.append('confidence', String(confidence))
    try {
      const response = await fetch(`${api}/api/detect/${video ? 'video' : 'image'}`, {
        method: 'POST', body: form,
      })
      const data = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(typeof data?.detail === 'string' ? data.detail : `Yêu cầu thất bại (HTTP ${response.status}).`)
      }
      const { media_base64, media_type, ...summary } = data
      const bytes = Uint8Array.from(atob(media_base64), char => char.charCodeAt(0))
      setResultUrl(URL.createObjectURL(new Blob([bytes], { type: media_type })))
      setResult(summary)
    } catch (failure) {
      setError(failure instanceof TypeError ? 'Không kết nối được API. Hãy thử lại.' : failure.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <header><div className="shell brand">YOLO <span>Phát hiện đối tượng</span></div></header>
      <main className="shell">
        <h1>Phát hiện đối tượng trong ảnh và video</h1>
        <form className="controls" onSubmit={submit}>
          <div>
            <label htmlFor="file">Ảnh hoặc video</label>
            <input id="file" type="file" accept=".jpg,.jpeg,.png,.mp4" onChange={selectFile} disabled={busy || !config} required />
            {config && <small>JPG, JPEG, PNG, MP4 · {config.max_upload_mb} MiB · Video ≤ {config.max_video_seconds} giây, {config.max_video_width}×{config.max_video_height}, 30 fps</small>}
          </div>
          <div>
            <label htmlFor="confidence">Ngưỡng tin cậy <output htmlFor="confidence">{format.format(confidence * 100)}%</output></label>
            <input id="confidence" type="range" min="0.01" max="1" step="0.01" value={confidence} disabled={busy || !config} onChange={event => setConfidence(Number(event.target.value))} />
          </div>
          <button disabled={!file || busy}>{busy ? 'Đang xử lý…' : 'Phát hiện'}</button>
        </form>
        {busy && <p role="status">YOLO đang phân tích {video ? 'từng khung hình' : 'ảnh'}.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <div className="panels">
          <section>
            <h2>Xem trước</h2>
            <div className="media">{preview ? <Media url={preview} video={video} label="File gốc" /> : <p>Chọn file để xem trước.</p>}</div>
          </section>
          <section>
            <h2>Kết quả</h2>
            <div className="media">{resultUrl ? <Media url={resultUrl} video={video} label="Kết quả phát hiện" /> : <p>Kết quả sẽ hiển thị sau khi xử lý.</p>}</div>
            {result && <div className="summary" role="status">
              <p><strong>{result.total}</strong> lượt phát hiện · {format.format(result.processing_ms / 1000)} giây{video && ` · ${result.frames} khung hình`}</p>
              {video && <a href={resultUrl} download="yolo-result.mp4">Tải video kết quả</a>}
              {!result.total && <p>Không phát hiện đối tượng ở ngưỡng đã chọn.</p>}
              {result.total > 0 && <table>
                <thead><tr><th scope="col">Lớp</th><th scope="col">Số lượt</th></tr></thead>
                <tbody>{Object.entries(result.counts).map(([label, count]) => <tr key={label}><td>{label}</td><td>{count}</td></tr>)}</tbody>
              </table>}
              {result.detections?.length > 0 && <details><summary>Độ tin cậy và tọa độ</summary>
                <table>
                  <thead><tr><th scope="col">Lớp</th><th scope="col">Tin cậy</th><th scope="col">Khung (px)</th></tr></thead>
                  <tbody>{result.detections.map(({ label, confidence, xyxy }, index) => (
                    <tr key={index}><td>{label}</td><td>{format.format(confidence * 100)}%</td><td>{xyxy.join(', ')}</td></tr>
                  ))}</tbody>
                </table>
              </details>}
            </div>}
          </section>
        </div>
      </main>
    </>
  )
}

createRoot(document.getElementById('root')).render(<App />)
