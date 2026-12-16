import type { ReactNode } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card";

export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-sm space-y-4">
        <p className="text-center text-2xl font-bold text-indigo-600">QueryPilot</p>
        <Card>
          <CardHeader>
            <CardTitle>{title}</CardTitle>
          </CardHeader>
          <CardContent>{children}</CardContent>
        </Card>
      </div>
    </main>
  );
}
