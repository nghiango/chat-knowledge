import React from 'react'

export default function Collection({ names, value, change, label = 'Search scope' }) {
  const choices = value && !names.includes(value) ? [value, ...names] : names
  return <select aria-label={label} title={label} value={value ?? '*'}
    onChange={e => change(e.target.value === '*' ? null : e.target.value.slice(1))}>
    <option value="*">All documents</option>
    <option value=":">Unfiled</option>
    {choices.map(name => <option value={':' + name} key={name}>{name}</option>)}
  </select>
}
