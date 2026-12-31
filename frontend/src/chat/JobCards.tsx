import { ArrowUpRight, Briefcase } from "lucide-react";
import type { JobCard } from "../api";

function Skills({ label, skills }: { label: string; skills: string[] }) {
  if (!skills.length) return null;
  return (
    <p className="text-[13px] text-muted">
      <span className="font-semibold text-ink">{label}</span> {skills.join(", ")}
    </p>
  );
}

export function JobCards({ jobs }: { jobs: JobCard[] }) {
  return (
    <ul className="mt-2 divide-y divide-line overflow-hidden rounded-lg border border-line">
      {jobs.map(({ job, ...match }) => (
        <li key={job.link} className="space-y-1 bg-white p-3">
          <div className="flex items-start gap-2.5">
            <Briefcase size={18} className="mt-0.5 shrink-0 text-muted" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="font-semibold leading-snug">{job.title}</p>
              <p className="text-[13px] text-muted">
                {[job.company, job.locations.join(" / "), job.experience].filter(Boolean).join(" · ")}
              </p>
            </div>
            {match.score > 0 && (
              <span className="shrink-0 rounded-full bg-[#e7f5ef] px-2 py-0.5 text-xs font-semibold text-brand">
                {match.score}% match
              </span>
            )}
          </div>
          {match.stretch && (
            <p className="text-[13px] font-semibold text-[#8a5a00]">Stretch option</p>
          )}
          {match.reason && <p className="text-[13px]">{match.reason}</p>}
          <Skills label="You have:" skills={match.matched_skills} />
          <Skills label="Not in your resume:" skills={match.missing_skills} />
          {match.notes.map((note) => (
            <p key={note} className="text-[13px] text-muted">
              {note}
            </p>
          ))}
          <a
            href={job.link}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 py-1 text-sm font-semibold text-[#027eb5] hover:underline"
          >
            View job <ArrowUpRight size={15} aria-hidden />
          </a>
        </li>
      ))}
    </ul>
  );
}
