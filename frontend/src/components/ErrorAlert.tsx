import { Alert } from '@tedi-design-system/react/tedi';
import { messageFor } from './errorMessages';

export function ErrorAlert({ code, status }: { code?: string; status: number }) {
  return (
    <Alert type="danger">
      {messageFor(code, status)}
    </Alert>
  );
}
