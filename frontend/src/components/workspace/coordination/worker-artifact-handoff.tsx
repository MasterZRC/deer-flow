import { ChevronRight, Download } from "lucide-react";

import { coordinationArtifactUrl, type TaskSummary } from "@/core/coordination";
import { useI18n } from "@/core/i18n/hooks";
import { getFileName } from "@/core/utils/files";
import { cn } from "@/lib/utils";

export function WorkerArtifactHandoff({
  execution,
  className,
}: {
  execution: TaskSummary["execution"] | undefined;
  className?: string;
}) {
  const { t } = useI18n();
  if (!execution?.artifact_handoff) return null;

  const file = execution.artifact_handoff;
  const labels = t.coordinationTasks.artifactHandoff;
  const status =
    file.last_read_execution_id === null
      ? labels.noRead
      : file.last_read_execution_id === execution.id
        ? labels.readThisTurn
        : labels.readEarlier;

  return (
    <details
      className={cn("group @container min-w-0 shrink-0 text-xs", className)}
    >
      <summary className="hover:bg-muted focus-visible:ring-ring flex cursor-pointer list-none items-center gap-2 rounded-md px-3 py-2 focus-visible:ring-2 focus-visible:ring-inset [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden
          className="text-muted-foreground size-4 shrink-0 group-open:rotate-90"
        />
        <span className="flex min-w-0 flex-1 flex-col gap-x-3 gap-y-0.5 @md:flex-row @md:items-center">
          <span className="flex min-w-0 flex-1 items-center gap-2">
            <span className="text-muted-foreground shrink-0">
              {labels.title}
            </span>
            <bdi
              className="truncate text-sm font-medium"
              title={file.source_path}
            >
              {getFileName(file.source_path)}
            </bdi>
          </span>
          <span className="text-muted-foreground" aria-live="polite">
            {status}
          </span>
        </span>
      </summary>
      <div className="max-h-40 space-y-1 overflow-y-auto px-3 pb-2 pl-9">
        <code className="block break-all">{file.source_path}</code>
        <p className="text-muted-foreground">
          {labels.sha256}{" "}
          <code className="break-all select-all">{file.sha256}</code>
        </p>
        <div className="flex flex-wrap items-center justify-between gap-x-2">
          <span className="text-muted-foreground">
            {labels.size(file.size)}
          </span>
          <a
            href={coordinationArtifactUrl(
              file.source_task_id,
              file.artifact_id,
            )}
            download
            className="focus-visible:ring-ring inline-flex min-h-8 items-center gap-1 rounded-md underline-offset-4 hover:underline focus-visible:ring-2"
          >
            <Download aria-hidden className="size-4" />
            {labels.download}
          </a>
        </div>
      </div>
    </details>
  );
}
