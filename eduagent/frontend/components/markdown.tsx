import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Raw HTML in replies is not rendered, and links open outside the app. Images are dropped so a reply cannot load remote content. */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="prose-chat break-words">
      <ReactMarkdown remarkPlugins={[remarkGfm]} disallowedElements={["img"]} components={{ a: ({ href, children: text }) => <a href={href} target="_blank" rel="noreferrer nofollow">{text}</a> }}>
        {children}
      </ReactMarkdown>
    </div>
  );
}
