export default function Button({
  as: Component = 'button',
  variant = 'primary',
  className = '',
  children,
  ...props
}) {
  const base = variant === 'primary' ? 'btn-primary' : 'btn-secondary'
  return (
    <Component className={`${base} ${className}`} {...props}>
      {children}
    </Component>
  )
}
