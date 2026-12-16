import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { FormField } from "../components/FormField";
import { Button } from "../components/ui/button";
import { AuthLayout } from "../features/auth/AuthLayout";
import { useLogin } from "../features/auth/hooks";

const schema = z.object({
  email: z.email("올바른 이메일 형식이 아닙니다."),
  password: z.string().min(1, "비밀번호를 입력해 주세요."),
});
type FormValues = z.infer<typeof schema>;

export function LoginPage() {
  const navigate = useNavigate();
  const login = useLogin();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onSubmit = (values: FormValues) =>
    login.mutate(values, { onSuccess: () => navigate("/workspaces", { replace: true }) });

  return (
    <AuthLayout title="로그인">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <FormField
          label="이메일"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register("email")}
        />
        <FormField
          label="비밀번호"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register("password")}
        />
        {login.error && (
          <p role="alert" className="text-sm text-red-600">
            {login.error.message}
          </p>
        )}
        <Button type="submit" className="w-full" disabled={login.isPending}>
          로그인
        </Button>
        <p className="text-center text-sm text-slate-600">
          계정이 없으신가요?{" "}
          <Link to="/register" className="text-indigo-600 hover:underline">
            회원가입
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
