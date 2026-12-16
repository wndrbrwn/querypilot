import userEvent from "@testing-library/user-event";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderWithProviders, stubFetch } from "../test/utils";
import { RegisterPage } from "./RegisterPage";

describe("RegisterPage", () => {
  it("짧은 비밀번호는 요청 없이 막는다", async () => {
    const fetchMock = stubFetch();
    renderWithProviders(<RegisterPage />);

    await userEvent.type(screen.getByLabelText("이메일"), "a@example.com");
    await userEvent.type(screen.getByLabelText("비밀번호"), "short");
    await userEvent.type(screen.getByLabelText("비밀번호 확인"), "short");
    await userEvent.click(screen.getByRole("button", { name: "가입하기" }));

    expect(await screen.findByText("비밀번호는 10자 이상이어야 합니다.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("비밀번호 확인이 다르면 막는다", async () => {
    const fetchMock = stubFetch();
    renderWithProviders(<RegisterPage />);

    await userEvent.type(screen.getByLabelText("이메일"), "a@example.com");
    await userEvent.type(screen.getByLabelText("비밀번호"), "correct-horse-1");
    await userEvent.type(screen.getByLabelText("비밀번호 확인"), "correct-horse-2");
    await userEvent.click(screen.getByRole("button", { name: "가입하기" }));

    expect(await screen.findByText("비밀번호가 일치하지 않습니다.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
