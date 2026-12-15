import { Col, Container, Modal, Row } from 'react-bootstrap';
import { SellerType, VipEvent } from '@/types/public';
import { ArtistPageProps } from '@/types/props';
import EventRowV2 from '../common/EventRowV2';
import { JSX } from 'react/jsx-runtime';
import VipConfirmationModal from '../common/VipConfirmationModal';
import { useState } from 'react';
import { useWindowSize } from '@/hooks/useWindowSize';

export default function ArtistsEventsControlV2(props: ArtistPageProps) {
  const { page } = props;
  const windowSize = useWindowSize();
  const [show, setShow] = useState<boolean>(false);
  const [showVip, setShowVip] = useState<boolean>(false);
  const [vipConfirmText, setVipConfirmText] = useState<string | undefined>(undefined);
  const [vipUrl, setVipUrl] = useState<string>('');

  const internalDomain = `${process.env.NEXT_PUBLIC_DOMAIN}`;

  const handleClose = () => setShow(false);
  const handleShow = () => setShow(true);

  const handleCloseVip = () => setShowVip(false);
  const handleShowVip = () => setShowVip(true);

  const openUrl = (url: string) => {
    const isInternal = url.indexOf(internalDomain) > 0;
    if (isInternal) {
      window.open(url);
    } else {
      handleShow();
      setTimeout(() => {
        window.open(url);
        handleClose();
      }, 1500);
    }
  };

  const openVipUrl = (
    url: string,
    showVipModal: boolean,
    confirmTextOverride: string | undefined,
  ) => {
    if (showVipModal) {
      setVipConfirmText(confirmTextOverride);
      setVipUrl(url);
      handleShowVip();
    } else if (windowSize.isMobile) {
      window.location.href = url;
    } else {
      window.open(url);
    }
  };

  const events: VipEvent[] = page?.events ?? [];

  const eventRows: JSX.Element[] = [];
  for (const evt of events) {
    eventRows.push(
      <EventRowV2
        key={evt.eventId}
        Event={evt}
        OpenUrl={openUrl}
        OpenVipUrl={openVipUrl}
        SellerType={SellerType.Artist}
      />,
    );
  }

  return (
    <Container className="artistSection">
      <Row>
        <Col>
          <h3 className="upcoming-events">Upcoming Events</h3>
        </Col>
      </Row>
      <Row>
        <Col hidden={eventRows.length > 0} className="no-events">
          No events at this time
        </Col>
        <Col className="event-row-container" hidden={eventRows.length === 0}>
          {eventRows}
        </Col>
      </Row>
      <Row>
        <Col>
          <Modal
            show={show}
            onHide={handleClose}
            centered
            dialogClassName="redirect-modal"
          >
            <Modal.Body className="redirect-box-container">
              <div className="redirect-box">
                <div>You are being redirected to an external website</div>
              </div>
            </Modal.Body>
          </Modal>

          <VipConfirmationModal
            show={showVip}
            onHide={handleCloseVip}
            vipConfirmText={vipConfirmText}
            url={vipUrl}
            isMobile={windowSize.isMobile}
          />
        </Col>
      </Row>
    </Container>
  );
}
