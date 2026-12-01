import Link from "next/link";

/**
 * The mark: a speech bubble in ink with a highlighter tick, the product in
 * one picture: a reply drafted, a person approves it.
 */
export function Mark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className}>
      <path
        d="M6 4h20a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4H14l-6 5v-5H6a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4Z"
        fill="var(--brand)"
      />
      <path
        d="m9.5 14.5 4.5 4.5 9-9"
        fill="none"
        stroke="var(--brand-tick)"
        strokeWidth="3.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** The mark and the name, linking home. */
export function Brand({ href = "/" }: { href?: string }) {
  return (
    <Link
      href={href}
      className="inline-flex shrink-0 items-center gap-2 text-[1.05rem] font-bold [font-stretch:82%]"
    >
      <Mark />
      inbox-agent
    </Link>
  );
}
