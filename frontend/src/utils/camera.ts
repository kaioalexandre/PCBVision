/** Prefer external USB camera (index 1), fallback to 0 or first available. */
export function preferredCameraIndex(devices: { index: number }[]): number {
  if (devices.some((d) => d.index === 1)) return 1
  if (devices.some((d) => d.index === 0)) return 0
  return devices[0]?.index ?? 1
}
