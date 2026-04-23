import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import App from "./app/App";

describe("App shell", () => {
  test("renders command center shell", () => {
    render(<App />);
    expect(screen.getAllByRole("banner")[0]).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByText(/Command Center/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Run timeline panel/i)).toBeInTheDocument();
  });
});
