export type CodeLabTaskStatus = "completed" | "active" | "locked";

export interface CodeLabTask {
  id: string;
  title: string;
  hint: string;
  status: CodeLabTaskStatus;
}

export function getCodeLabTasks(code: string, snippetSaved: boolean): CodeLabTask[] {
  const nonEmptyLines = code.split(/\r?\n/).filter((line) => line.trim().length > 0);
  const requirements = [
    code.toLowerCase().includes("hello, builders!"),
    nonEmptyLines.length >= 2,
    snippetSaved,
  ];
  const tasks = [
    {
      id: "personalize-greeting",
      title: 'Change the greeting to include "Hello, builders!"',
      hint: "Update the text inside your print, log, heading, or message statement. This checks for the text only; it does not execute the program.",
    },
    {
      id: "add-source-line",
      title: "Add at least one more non-empty source line.",
      hint: "Press Enter to add a source line. A visual wrap of a long line does not count as a new source line.",
    },
    {
      id: "save-snippet",
      title: "Save locally or download your finished snippet.",
      hint: "Use Save locally to keep one snippet in this browser, or Download source to keep a file on your device.",
    },
  ];

  let earlierTaskIncomplete = false;
  return tasks.map((task, index) => {
    const complete = requirements[index] ?? false;
    const status: CodeLabTaskStatus = earlierTaskIncomplete ? "locked" : complete ? "completed" : "active";
    if (!complete) earlierTaskIncomplete = true;
    return { ...task, status };
  });
}