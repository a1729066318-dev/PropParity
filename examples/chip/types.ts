export interface ChipProps {
  size: number
  label: string
  selectedColor?: string
  onToggle?: (active: boolean, event: MouseEvent) => void
}
