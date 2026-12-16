import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormField } from "../components/FormField";
import { Button } from "../components/ui/button";
import { useCreateWorkspace, useWorkspaces } from "../features/workspaces/hooks";
import { WorkspaceItem } from "../features/workspaces/WorkspaceItem";

const schema = z.object({
  name: z.string().trim().min(1, "이름을 입력해 주세요.").max(100, "100자 이하로 입력해 주세요."),
});
type FormValues = z.infer<typeof schema>;

export function WorkspacesPage() {
  const { data, isPending, error } = useWorkspaces();
  const create = useCreateWorkspace();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onSubmit = ({ name }: FormValues) =>
    create.mutate(name, { onSuccess: () => reset() });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Workspace</h1>

      <form onSubmit={handleSubmit(onSubmit)} className="flex items-start gap-2" noValidate>
        <div className="flex-1">
          <FormField label="새 Workspace 이름" error={errors.name?.message} {...register("name")} />
        </div>
        <Button type="submit" className="mt-6" disabled={create.isPending}>
          만들기
        </Button>
      </form>
      {create.error && (
        <p role="alert" className="text-sm text-red-600">
          {create.error.message}
        </p>
      )}

      {isPending && <p className="text-sm text-slate-500">불러오는 중...</p>}
      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error.message}
        </p>
      )}
      {data && data.length === 0 && (
        <p className="text-sm text-slate-500">아직 Workspace가 없습니다. 위에서 하나 만들어 보세요.</p>
      )}
      {data && data.length > 0 && (
        <ul className="space-y-2">
          {data.map((ws) => (
            <WorkspaceItem key={ws.id} workspace={ws} />
          ))}
        </ul>
      )}
    </div>
  );
}
