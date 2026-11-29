// Barre tricolore de la charte AFI (bleu, orange, jaune) : décorative.
export function Tricolore({ className = "" }: { className?: string }) {
  return (
    <span aria-hidden className={`flex items-center gap-1.5 ${className}`}>
      <span className="h-1 w-7 rounded bg-bleu-clair" /><span className="h-1 w-5 rounded bg-orange" /><span className="h-1 w-3.5 rounded bg-jaune" />
    </span>
  );
}
