import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { FormField } from "../components/FormField";
import { Button } from "../components/ui/button";
import { AuthLayout } from "../features/auth/AuthLayout";
import { useRegister } from "../features/auth/hooks";

const schema = z
  .object({
    email: z.email("올바른 이메일 형식이 아닙니다."),
    password: z
      .string()
      .min(10, "비밀번호는 10자 이상이어야 합니다.")
      .max(128, "비밀번호는 128자 이하여야 합니다."),
    confirm: z.string(),
  })
  .refine((d) => d.password === d.confirm, {
    message: "비밀번호가 일치하지 않습니다.",
    path: ["confirm"],
  });
type FormValues = z.infer<typeof schema>;

export function RegisterPage() {
  const navigate = useNavigate();
  const registerUser = useRegister();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onSubmit = ({ email, password }: FormValues) =>
    registerUser.mutate(
      { email, password },
      { onSuccess: () => navigate("/workspaces", { replace: true }) },
    );

  return (
    <AuthLayout title="회원가입">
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
          autoComplete="new-password"
          error={errors.password?.message}
          {...register("password")}
        />
        <FormField
          label="비밀번호 확인"
          type="password"
          autoComplete="new-password"
          error={errors.confirm?.message}
          {...register("confirm")}
        />
        {registerUser.error && (
          <p role="alert" className="text-sm text-red-600">
            {registerUser.error.message}
          </p>
        )}
        <Button type="submit" className="w-full" disabled={registerUser.isPending}>
          가입하기
        </Button>
        <p className="text-center text-sm text-slate-600">
          이미 계정이 있으신가요?{" "}
          <Link to="/login" className="text-indigo-600 hover:underline">
            로그인
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
