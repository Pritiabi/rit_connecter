export default function Card({ className = '', children }) {
  return <div className={`card-surface ${className}`}>{children}</div>
}
