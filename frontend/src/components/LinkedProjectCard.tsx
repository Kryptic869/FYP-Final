import * as React from 'react';
import Card from '@mui/joy/Card';
import CardContent from '@mui/joy/CardContent';
import CardActions from '@mui/joy/CardActions';
import Typography from '@mui/joy/Typography';
import Button from '@mui/joy/Button';


export interface LinkedProject {
    id: string;
    githubName: string;
    trelloName: string;
    githubUrl: string;
    trelloUrl: string;
}

interface LinkedProjectCardProps {
    project: LinkedProject;
}

const LinkedProjectCard: React.FC<LinkedProjectCardProps> = ({ project }) => (
    <Card variant="outlined" sx={{ width: 420, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', alignItems: 'center' }}>
        <CardContent>
            <Typography level="h2" fontSize="lg" sx={{ mb: 1 }}>
                '{project.githubName}' - GitHub
                <br />
                <span style={{ display: 'block', height: 16 }} />
                {"↕"} {/* Arrow to indicate connection */}
                <br />
                <span style={{ display: 'block', height: 16 }} />
                '{project.trelloName}' - Trello
            </Typography>
        </CardContent>

        <CardActions>
            <Button component="a" href={project.githubUrl} target="_blank" size="sm">
                View on GitHub
            </Button>

            <Button component="a" href={project.trelloUrl} target="_blank" size="sm">
                View on Trello
            </Button>

            <Button component="a" href={"/linking?project-id=" + project.id} size="sm">
                Edit List Statuses
            </Button>
        </CardActions>

    </Card>
);


export default LinkedProjectCard;