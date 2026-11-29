// WAV mono 16 kHz pour la transcription locale (/api/upload/voix) : l'audio ne quitte pas la machine.
export function encodeWav16k(chunks: Float32Array[], srcRate: number): Blob {
  const total = chunks.reduce((a, c) => a + c.length, 0);
  const merged = new Float32Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.length; }
  const ratio = srcRate / 16000, outLen = Math.max(1, Math.round(total / ratio));
  const v = new DataView(new ArrayBuffer(44 + outLen * 2));
  const str = (p: number, s: string) => { for (let i = 0; i < s.length; i++) v.setUint8(p + i, s.charCodeAt(i)); };
  str(0, "RIFF"); v.setUint32(4, 36 + outLen * 2, true); str(8, "WAVE"); str(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 16000, true);
  v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, "data"); v.setUint32(40, outLen * 2, true);
  for (let i = 0; i < outLen; i++) {
    const pos = i * ratio, idx = Math.floor(pos), frac = pos - idx;
    const s0 = merged[idx] || 0, s1 = merged[Math.min(idx + 1, total - 1)] || s0;
    const s = Math.max(-1, Math.min(1, s0 + (s1 - s0) * frac));
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([v.buffer], { type: "audio/wav" });
}
