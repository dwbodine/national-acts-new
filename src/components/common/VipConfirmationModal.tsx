'use client';

import { Modal } from 'react-bootstrap';
import { VipConfirmationTextDefault } from '@/constants';

interface VipConfirmationModalProps {
  show: boolean;
  onHide: () => void;
  vipConfirmText?: string;
  url: string;
  isMobile?: boolean;
}

export default function VipConfirmationModal({
  show,
  onHide,
  vipConfirmText,
  url,
  isMobile,
}: VipConfirmationModalProps) {

  const openUrl = (vipUrl: string) => {
    if (isMobile) {
      window.location.href = vipUrl;
    } else {
      window.open(vipUrl);
    }
    if (onHide) {
      onHide();
    }
  }

  return (
    <Modal show={show} onHide={onHide} centered dialogClassName="redirect-modal-vip">
      <Modal.Body className="redirect-box-container">
        <div className="redirect-box">
          <div>{vipConfirmText ?? VipConfirmationTextDefault}</div>
          <div className="redirect-box__buttons">
            <button
              type="button"
              onClick={() => openUrl(url)}
              className="redirect-box__button"
            >
              Agree
            </button>
            <button
              type="button"
              className="redirect-box__button"
              onClick={onHide}
            >
              Disagree
            </button>
          </div>
        </div>
      </Modal.Body>
    </Modal>
  );
}
