function readableKey(value: string) {
  return value.replaceAll('_', ' ')
}

function EvidenceValue({value, depth}: {value: unknown; depth: number}) {
  if (value === null || value === undefined)
    return <span className="evidence-unavailable">Not available</span>
  if (typeof value === 'boolean')
    return <span>{value ? 'Yes' : 'No'}</span>
  if (typeof value !== 'object') {
    const stringValue = String(value)
    return /^[a-f0-9]{64}$/i.test(stringValue)
      ? <code className="evidence-digest">{stringValue}</code>
      : <span className="evidence-value">{stringValue || '(empty)'}</span>
  }

  if (Array.isArray(value)) return value.length
    ? <ol className="evidence-array">
      {value.map((item, index)=><li key={index}>
        {item !== null && typeof item === 'object'
          ? <details className="evidence-nested">
              <summary>Item {index+1}</summary>
              <EvidenceValue value={item} depth={depth+1}/>
            </details>
          : <EvidenceValue value={item} depth={depth+1}/>}
      </li>)}
    </ol>
    : <span className="evidence-unavailable">No entries</span>

  const entries=Object.entries(value)
  if (!entries.length) return <span className="evidence-unavailable">No fields</span>

  return <dl className="evidence-fields" data-depth={depth}>
    {entries.map(([key,item])=><div className="evidence-field" key={key}>
      <dt>{readableKey(key)}</dt>
      <dd>
        {item !== null && typeof item === 'object'
          ? <details className="evidence-nested">
              <summary>{Array.isArray(item)
                ? `${item.length} ${item.length===1?'entry':'entries'}`
                : `${Object.keys(item).length} fields`}</summary>
              <EvidenceValue value={item} depth={depth+1}/>
            </details>
          : <EvidenceValue value={item} depth={depth+1}/>}
      </dd>
    </div>)}
  </dl>
}

export default function ReadableEvidence({value}: {value: unknown}) {
  return <div className="readable-evidence">
    <EvidenceValue value={value} depth={0}/>
  </div>
}
