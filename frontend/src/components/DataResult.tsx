import { useState } from 'react'

export const readable = (key: string) =>
  key.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())

export default function DataResult({ value }: { value: unknown }) {
  const [expanded, setExpanded] = useState(false)

  if (value === null || value === undefined)
    return <p>No data returned.</p>

  if (Array.isArray(value)) {
    if (!value.length) return <p>No records found.</p>

    return (
      <div className="record-list">
        {value.map((item, index) => (
          <div className="record-item" key={index}>
            <DataResult value={item} />
          </div>
        ))}
      </div>
    )
  }

  if (typeof value === 'object') {
    return (
      <div className="result-fields">
        {Object.entries(value).map(([key, item]) => (
          <div className="result-field" key={key}>
            <span>{readable(key)}</span>
            <DataResult value={item} />
          </div>
        ))}
      </div>
    )
  }

  const text = String(value)

  return (
    <div className="result-value">
      {text.length > 250 && !expanded
        ? text.slice(0, 250) + '…'
        : text}
      {text.length > 250 && (
        <button
          className="text-action"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? 'Show less' : 'Show more'}
        </button>
      )}
    </div>
  )
}
