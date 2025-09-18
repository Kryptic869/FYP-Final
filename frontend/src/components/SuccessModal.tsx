import { Modal, ModalDialog, Typography, Button, Stack } from '@mui/joy';

export interface SuccessModalProps {
    open: boolean;
    onClose: () => void;
    onGoHome: () => void;
    onAddLink: () => void;
    onDashboard: () => void;
}

export default function SuccessModal({
    open,
    onClose,
    onGoHome,
    onAddLink,
    onDashboard,
}: SuccessModalProps) {
    return (
        <Modal open={open} onClose={onClose}>
            <ModalDialog
                aria-labelledby="success-dialog-title"
                aria-describedby="success-dialog-description"
            >
                <Typography id="success-dialog-title" level="h2" >
                    Success!
                </Typography>
                <Typography id="success-dialog-description" >
                    Your changes have been saved successfully.
                </Typography>

                <Stack direction="row" spacing={1} justifyContent="flex-end" mt={2}>
                    <Button variant="outlined" onClick={onGoHome}>
                        Home
                    </Button>
                    <Button variant="solid" onClick={onAddLink}>
                        Add New Project Link
                    </Button>
                    <Button variant="soft" onClick={onDashboard}>
                        Dashboard
                    </Button>
                </Stack>
            </ModalDialog>
        </Modal>
    );
}