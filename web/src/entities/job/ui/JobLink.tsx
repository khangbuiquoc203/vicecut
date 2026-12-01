import { Link } from "@tanstack/react-router";

import { useTranslation } from "@/shared/i18n";

/** "Open job": the Jobs page with this job picked. */
export function JobLink({ jobId }: { jobId: string }) {
  const { t } = useTranslation();
  return (
    <Link to="/jobs" search={{ job: jobId }} className="font-medium text-accent-strong underline">
      {t("jobs.open")}
    </Link>
  );
}
